"""Tests for the pure parts of mxw01.py: CRC, command framing, rendering and packing.

Run from the repo root:  .venv/bin/python -m unittest discover -s tests
Nothing here talks to a printer or to Bluetooth.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mxw01  # noqa: E402

LINE = mxw01.BYTES_PER_LINE  # 48 bytes = 384 pixels


class Crc8(unittest.TestCase):
    def test_check_value(self):
        # The published check value for CRC-8 (poly 0x07, init 0x00) over "123456789".
        self.assertEqual(mxw01._crc8(b"123456789"), 0xF4)

    def test_small_inputs(self):
        self.assertEqual(mxw01._crc8(b""), 0x00)
        self.assertEqual(mxw01._crc8(b"\x00"), 0x00)
        self.assertEqual(mxw01._crc8(b"\x01"), 0x07)  # one shift of the polynomial


class BuildCommand(unittest.TestCase):
    def test_status_request_bytes(self):
        # 22 21 | cmd | 00 | len lo hi | payload | crc8(payload) | FF
        self.assertEqual(mxw01.build_command(mxw01.CMD_GET_STATUS), bytes.fromhex("2221a1000100" "00" "00" "ff"))

    def test_payload_crc_and_trailer(self):
        payload = b"123456789"
        packet = mxw01.build_command(mxw01.CMD_PRINT_REQUEST, payload)
        self.assertEqual(packet[:4], bytes([0x22, 0x21, 0xA9, 0x00]))
        self.assertEqual(packet[4:6], bytes([9, 0]))
        self.assertEqual(packet[6:-2], payload)
        self.assertEqual(packet[-2:], bytes([0xF4, 0xFF]))

    def test_length_is_little_endian(self):
        packet = mxw01.build_command(0xA9, bytes(300))  # 300 = 0x012C
        self.assertEqual(packet[4:6], bytes([0x2C, 0x01]))
        self.assertEqual(len(packet), 6 + 300 + 2)


class PackBitmap(unittest.TestCase):
    def image(self, height, black=()):
        img = Image.new("1", (mxw01.PRINT_WIDTH, height), 1)  # 1 = white
        for x, y in black:
            img.putpixel((x, y), 0)
        return img

    def test_white_image_is_all_zero_and_padded_to_the_minimum(self):
        data = mxw01.pack_bitmap(self.image(1))
        self.assertEqual(data, bytes(LINE * mxw01.MIN_LINES))
        self.assertEqual(mxw01.line_count(data), mxw01.MIN_LINES)

    def test_padding_after_a_short_image_is_blank(self):
        black_line = Image.new("1", (mxw01.PRINT_WIDTH, 1), 0)
        data = mxw01.pack_bitmap(black_line)
        self.assertEqual(data[:LINE], b"\xff" * LINE)
        self.assertEqual(data[LINE:], bytes(LINE * (mxw01.MIN_LINES - 1)))

    def test_tall_image_is_not_padded(self):
        self.assertEqual(len(mxw01.pack_bitmap(self.image(100))), LINE * 100)

    def test_black_is_one_and_the_leftmost_pixel_is_the_low_bit(self):
        data = mxw01.pack_bitmap(self.image(2, black=[(0, 0), (7, 0), (8, 0), (383, 0), (9, 1)]))
        first, second = data[:LINE], data[LINE:2 * LINE]
        self.assertEqual(first[0], 0b10000001)   # x=0 -> bit 0, x=7 -> bit 7
        self.assertEqual(first[1], 0b00000001)   # x=8 -> next byte, bit 0
        self.assertEqual(first[47], 0b10000000)  # x=383 -> last byte, bit 7
        self.assertEqual(sum(first[2:47]), 0)
        self.assertEqual(second[1], 0b00000010)  # x=9 on the second line
        self.assertEqual(sum(second) - second[1], 0)

    def test_pixels_past_the_print_width_are_dropped(self):
        img = Image.new("1", (mxw01.PRINT_WIDTH + 16, mxw01.MIN_LINES), 0)  # all black, too wide
        data = mxw01.pack_bitmap(img)
        self.assertEqual(data, b"\xff" * (LINE * mxw01.MIN_LINES))

    def test_other_modes_are_converted(self):
        grey = Image.new("L", (mxw01.PRINT_WIDTH, mxw01.MIN_LINES), 0)  # black
        self.assertEqual(mxw01.pack_bitmap(grey), b"\xff" * (LINE * mxw01.MIN_LINES))


class RenderBitmap(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.dir.cleanup()

    def save(self, img):
        path = os.path.join(self.dir.name, "in.png")
        img.save(path)
        return path

    def test_scales_to_the_print_width_and_keeps_the_aspect_ratio(self):
        bw = mxw01.render_bitmap(self.save(Image.new("L", (768, 200), 255)))
        self.assertEqual((bw.mode, bw.size), ("1", (384, 100)))

    def test_rotate_90_swaps_the_sides_before_scaling(self):
        bw = mxw01.render_bitmap(self.save(Image.new("L", (768, 200), 255)), rotate=90)
        self.assertEqual(bw.size, (384, 1475))  # 200x768 scaled to 384 wide: 768 * 384 / 200 = 1474.56

    def test_rotate_true_means_180(self):
        img = Image.new("L", (384, 100), 255)
        img.putpixel((0, 0), 0)
        bw = mxw01.render_bitmap(self.save(img), rotate=True, dither=False)
        self.assertEqual(bw.size, (384, 100))
        self.assertEqual(bw.getpixel((383, 99)), 0)
        self.assertNotEqual(bw.getpixel((0, 0)), 0)

    def test_rotate_must_be_a_multiple_of_90(self):
        with self.assertRaises(ValueError):
            mxw01.render_bitmap(self.save(Image.new("L", (384, 100), 255)), rotate=45)

    def test_mirror_flips_left_to_right(self):
        img = Image.new("L", (384, 100), 255)
        img.paste(0, (0, 0, 192, 100))  # left half black
        bw = mxw01.render_bitmap(self.save(img), mirror=True, dither=False)
        self.assertNotEqual(bw.getpixel((0, 50)), 0)
        self.assertEqual(bw.getpixel((383, 50)), 0)

    def test_threshold_without_dither(self):
        # 128 and below print black, 129 and above stay white.
        at = mxw01.render_bitmap(self.save(Image.new("L", (384, 100), 128)), dither=False)
        above = mxw01.render_bitmap(self.save(Image.new("L", (384, 100), 129)), dither=False)
        self.assertEqual(mxw01.pack_bitmap(at), b"\xff" * (LINE * 100))
        self.assertEqual(mxw01.pack_bitmap(above), bytes(LINE * 100))

    def test_default_dithers_mid_grey_instead_of_thresholding_it(self):
        # A flat 128 grey thresholds to solid black. Dithered, about half the dots print.
        bw = mxw01.render_bitmap(self.save(Image.new("L", (384, 100), 128)))
        black = sum(bin(b).count("1") for b in mxw01.pack_bitmap(bw))
        self.assertGreater(black, 0.4 * 384 * 100)
        self.assertLess(black, 0.6 * 384 * 100)

    def test_invert(self):
        bw = mxw01.render_bitmap(self.save(Image.new("L", (384, 100), 255)), invert=True, dither=False)
        self.assertEqual(mxw01.pack_bitmap(bw), b"\xff" * (LINE * 100))

    def test_transparent_pixels_print_white(self):
        clear = Image.new("RGBA", (384, 100), (0, 0, 0, 0))  # black, fully transparent
        bw = mxw01.render_bitmap(self.save(clear), dither=False)
        self.assertEqual(mxw01.pack_bitmap(bw), bytes(LINE * 100))

    def test_image_to_lines_renders_then_packs(self):
        path = self.save(Image.new("L", (384, 100), 0))
        self.assertEqual(mxw01.image_to_lines(path, dither=False), b"\xff" * (LINE * 100))


class PrinterStatusText(unittest.TestCase):
    def text(self, code):
        return mxw01.PrinterStatus(printing=False, battery=80, temperature=30, ok=code == 0, error_code=code).error_text

    def test_known_and_unknown_codes(self):
        self.assertEqual(self.text(0), "OK")
        self.assertEqual(self.text(1), "No paper")
        self.assertEqual(self.text(9), "No paper")
        self.assertEqual(self.text(4), "Overheated")
        self.assertEqual(self.text(8), "Low battery")
        self.assertEqual(self.text(77), "Error 77")


if __name__ == "__main__":
    unittest.main()

"""Makes a QR code PNG for the check-in page.

    python make_qr.py https://your-project.vercel.app/checkin
"""
import argparse
import sys
from urllib.parse import urlparse

import qrcode


def main():
    parser = argparse.ArgumentParser(description="Make a QR code PNG for the check-in page.")
    parser.add_argument("url", help="for example https://your-project.vercel.app/checkin")
    parser.add_argument("--output", default="qr-checkin.png")
    args = parser.parse_args()

    address = urlparse(args.url)
    if address.scheme != "https" or not address.netloc or address.path != "/checkin":
        sys.exit("The address must start with https:// and end with /checkin")

    # High error correction: it still scans if the print gets scratched or wet
    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H, box_size=20, border=4)
    code.add_data(args.url)
    code.make(fit=True)
    code.make_image().save(args.output)
    print(f"Saved {args.output}, pointing to {args.url}")


if __name__ == "__main__":
    main()

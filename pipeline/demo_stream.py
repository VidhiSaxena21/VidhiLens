
import requests
import io
import hashlib
import fitz  # PyMuPDF
import xml.etree.ElementTree as ET
from urllib.parse import quote

BUCKET = "https://indian-supreme-court-judgments.s3.ap-south-1.amazonaws.com"
PREFIX = "data/pdf/year=2024/english/"

print("=" * 60)
print("VIDHILENS - STREAM ACQUISITION DEMO")
print("=" * 60)

# STEP 1: Ask S3 for one PDF filename
print("\n[1] Finding a PDF in AWS S3...")

list_url = BUCKET + "/"
response = requests.get(
    list_url,
    params={
        "list-type": "2",
        "prefix": PREFIX,
        "max-keys": "1"
    },
    timeout=30
)
response.raise_for_status()

root = ET.fromstring(response.content)
namespace = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}

key_element = root.find(".//s3:Contents/s3:Key", namespace)

if key_element is None:
    raise RuntimeError("No PDF found in the selected S3 folder.")

pdf_key = key_element.text
pdf_url = BUCKET + "/" + quote(pdf_key, safe="/")

print("PDF found:", pdf_key)

# STEP 2: Stream PDF bytes into memory
print("\n[2] Streaming PDF from AWS into RAM...")
print("No local PDF file will be created.")

pdf_buffer = io.BytesIO()
total_bytes = 0

with requests.get(pdf_url, stream=True, timeout=(15, 60)) as r:
    r.raise_for_status()

    for chunk in r.iter_content(chunk_size=64 * 1024):
        if chunk:
            pdf_buffer.write(chunk)
            total_bytes += len(chunk)

            print(
                f"\rReceived: {total_bytes / 1024:.1f} KB",
                end=""
            )

print("\nStream complete!")
print(f"Total bytes received: {total_bytes:,}")

# STEP 3: Generate SHA-256 fingerprint
print("\n[3] Calculating SHA-256...")

pdf_bytes = pdf_buffer.getvalue()
sha256_hash = hashlib.sha256(pdf_bytes).hexdigest()

print("SHA-256:", sha256_hash)

# STEP 4: Open PDF directly from memory
print("\n[4] Opening PDF from memory using PyMuPDF...")

document = fitz.open(
    stream=pdf_buffer,
    filetype="pdf"
)

print("Pages:", len(document))

# STEP 5: Extract text
print("\n[5] Extracting text...")

extracted_text = ""

for page_number, page in enumerate(document, start=1):
    page_text = page.get_text()
    extracted_text += page_text

    print(
        f"Page {page_number}: "
        f"{len(page_text)} characters extracted"
    )

print("\nExtracted text preview:")
print(extracted_text[:1000])

# STEP 6: Close temporary resources
document.close()
pdf_buffer.close()

print("\n[6] Temporary memory buffer closed.")
print("PDF was not saved as a local file.")

print("\nDEMO COMPLETE!")
print("=" * 60)

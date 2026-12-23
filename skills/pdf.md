---
name: pdf
description: PDF processing skill for Korean path PDFs. Use this skill when PDF path contains Korean characters.
license: Proprietary. LICENSE.txt has complete terms
---

# PDF Processing Guide

## 🛑 CRITICAL: PDF 내용을 읽을 때 = kordoc

PDF 의 내용을 읽어야 하면(저장·요약·분석) **쪽수·크기·경로 언어와 상관없이** [kordoc](https://github.com/chrisryugj/kordoc) 으로 Markdown 으로 바꾼 뒤 그 md 를 `Read` 로 읽는다. 변환할지 사용자에게 묻지 않는다. kordoc 이 기본이고, 쪽수가 적은 작은 PDF 는 `Read` 로 바로 읽어도 된다.

```bash
# 파일 이름은 명령에 적지 않는다 — PDF 의 절대 경로를 Write 로 <임시 폴더>/file.txt 에 한 줄로 적은 뒤 그대로
cp -- "$(cat "<임시 폴더>/file.txt")" "<임시 폴더>/input.pdf" && npx -y kordoc@latest "<임시 폴더>/input.pdf" -d "<임시 폴더>/doc"   # → <임시 폴더>/doc/input.md (그림이 있으면 doc/images/input/)
```

- 실패했을 때의 순서(확인된 판으로 한 번 더 → 그래도 안 되면 알리고 `Read`)는 `km-content-extraction.md` "PDF 파일 — kordoc 하나" 를 따른다.
- 참고 — Claude Code 의 알려진 버그: 한글 경로에서 Read 도구가 UTF-8 에러를 낸 사례가 있다 (GitHub Issue #18285, #14392).

---

## Overview

This guide covers essential PDF processing operations using Python libraries and command-line tools. For advanced features, JavaScript libraries, and detailed examples, see reference.md. If you need to fill out a PDF form, read forms.md and follow its instructions.

## Quick Start

### PDF → Markdown

PDF → Markdown 변환은 kordoc 하나로 한다(위 CRITICAL 절의 줄 그대로).

### Legacy: pypdf (for programmatic PDF manipulation)

```python
from pypdf import PdfReader, PdfWriter

# Read a PDF
reader = PdfReader("document.pdf")
print(f"Pages: {len(reader.pages)}")

# Extract text
text = ""
for page in reader.pages:
    text += page.extract_text()
```

## Python Libraries

### pypdf - Basic Operations

#### Merge PDFs
```python
from pypdf import PdfWriter, PdfReader

writer = PdfWriter()
for pdf_file in ["doc1.pdf", "doc2.pdf", "doc3.pdf"]:
    reader = PdfReader(pdf_file)
    for page in reader.pages:
        writer.add_page(page)

with open("merged.pdf", "wb") as output:
    writer.write(output)
```

#### Split PDF
```python
reader = PdfReader("input.pdf")
for i, page in enumerate(reader.pages):
    writer = PdfWriter()
    writer.add_page(page)
    with open(f"page_{i+1}.pdf", "wb") as output:
        writer.write(output)
```

#### Extract Metadata
```python
reader = PdfReader("document.pdf")
meta = reader.metadata
print(f"Title: {meta.title}")
print(f"Author: {meta.author}")
print(f"Subject: {meta.subject}")
print(f"Creator: {meta.creator}")
```

#### Rotate Pages
```python
reader = PdfReader("input.pdf")
writer = PdfWriter()

page = reader.pages[0]
page.rotate(90)  # Rotate 90 degrees clockwise
writer.add_page(page)

with open("rotated.pdf", "wb") as output:
    writer.write(output)
```

### pdfplumber - Text and Table Extraction

#### Extract Text with Layout
```python
import pdfplumber

with pdfplumber.open("document.pdf") as pdf:
    for page in pdf.pages:
        text = page.extract_text()
        print(text)
```

#### Extract Tables
```python
with pdfplumber.open("document.pdf") as pdf:
    for i, page in enumerate(pdf.pages):
        tables = page.extract_tables()
        for j, table in enumerate(tables):
            print(f"Table {j+1} on page {i+1}:")
            for row in table:
                print(row)
```

#### Advanced Table Extraction
```python
import pandas as pd

with pdfplumber.open("document.pdf") as pdf:
    all_tables = []
    for page in pdf.pages:
        tables = page.extract_tables()
        for table in tables:
            if table:  # Check if table is not empty
                df = pd.DataFrame(table[1:], columns=table[0])
                all_tables.append(df)

# Combine all tables
if all_tables:
    combined_df = pd.concat(all_tables, ignore_index=True)
    combined_df.to_excel("extracted_tables.xlsx", index=False)
```

### reportlab - Create PDFs

#### Basic PDF Creation
```python
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

c = canvas.Canvas("hello.pdf", pagesize=letter)
width, height = letter

# Add text
c.drawString(100, height - 100, "Hello World!")
c.drawString(100, height - 120, "This is a PDF created with reportlab")

# Add a line
c.line(100, height - 140, 400, height - 140)

# Save
c.save()
```

#### Create PDF with Multiple Pages
```python
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet

doc = SimpleDocTemplate("report.pdf", pagesize=letter)
styles = getSampleStyleSheet()
story = []

# Add content
title = Paragraph("Report Title", styles['Title'])
story.append(title)
story.append(Spacer(1, 12))

body = Paragraph("This is the body of the report. " * 20, styles['Normal'])
story.append(body)
story.append(PageBreak())

# Page 2
story.append(Paragraph("Page 2", styles['Heading1']))
story.append(Paragraph("Content for page 2", styles['Normal']))

# Build PDF
doc.build(story)
```

## Command-Line Tools

### pdftotext (poppler-utils)
```bash
# Extract text
pdftotext input.pdf output.txt

# Extract text preserving layout
pdftotext -layout input.pdf output.txt

# Extract specific pages
pdftotext -f 1 -l 5 input.pdf output.txt  # Pages 1-5
```

### qpdf
```bash
# Merge PDFs
qpdf --empty --pages file1.pdf file2.pdf -- merged.pdf

# Split pages
qpdf input.pdf --pages . 1-5 -- pages1-5.pdf
qpdf input.pdf --pages . 6-10 -- pages6-10.pdf

# Rotate pages
qpdf input.pdf output.pdf --rotate=+90:1  # Rotate page 1 by 90 degrees

# Remove password
qpdf --password=mypassword --decrypt encrypted.pdf decrypted.pdf
```

### pdftk (if available)
```bash
# Merge
pdftk file1.pdf file2.pdf cat output merged.pdf

# Split
pdftk input.pdf burst

# Rotate
pdftk input.pdf rotate 1east output rotated.pdf
```

## Common Tasks

### Extract Text from Scanned PDFs
```python
# Requires: pip install pytesseract pdf2image
import pytesseract
from pdf2image import convert_from_path

# Convert PDF to images
images = convert_from_path('scanned.pdf')

# OCR each page
text = ""
for i, image in enumerate(images):
    text += f"Page {i+1}:\n"
    text += pytesseract.image_to_string(image)
    text += "\n\n"

print(text)
```

### Add Watermark
```python
from pypdf import PdfReader, PdfWriter

# Create watermark (or load existing)
watermark = PdfReader("watermark.pdf").pages[0]

# Apply to all pages
reader = PdfReader("document.pdf")
writer = PdfWriter()

for page in reader.pages:
    page.merge_page(watermark)
    writer.add_page(page)

with open("watermarked.pdf", "wb") as output:
    writer.write(output)
```

### Extract Images
```bash
# Using pdfimages (poppler-utils)
pdfimages -j input.pdf output_prefix

# This extracts all images as output_prefix-000.jpg, output_prefix-001.jpg, etc.
```

### Password Protection
```python
from pypdf import PdfReader, PdfWriter

reader = PdfReader("input.pdf")
writer = PdfWriter()

for page in reader.pages:
    writer.add_page(page)

# Add password
writer.encrypt("userpassword", "ownerpassword")

with open("encrypted.pdf", "wb") as output:
    writer.write(output)
```

## Handling Large PDFs (10MB+)

When PDF files are too large for direct processing, use this 2-step selective approach:

### Step 1: Extract Text and Generate Structure Map

```python
import pdfplumber
import re

def extract_pdf_structure(pdf_path):
    """Extract TOC and section structure from large PDF"""
    output_path = pdf_path.replace('.pdf', '_extracted.txt')
    structure = []

    with pdfplumber.open(pdf_path) as pdf:
        with open(output_path, 'w', encoding='utf-8') as f:
            for i, page in enumerate(pdf.pages):
                text = page.extract_text() or ""
                f.write(f"--- Page {i+1} ---\n{text}\n\n")

                # Detect section headings (numbered or # prefixed)
                headings = re.findall(r'^(?:\d+\.?\s+|#+\s*)([A-Z][^.!?\n]{5,80})$',
                                     text, re.MULTILINE)
                for h in headings:
                    structure.append({'page': i+1, 'heading': h.strip()})

    return structure, output_path

# Usage
structure, txt_path = extract_pdf_structure("large_paper.pdf")
print("Document Structure:")
for item in structure:
    print(f"  Page {item['page']}: {item['heading']}")
```

### Step 2: Selective Section Reading

```python
def read_pdf_section(pdf_path, start_page, end_page):
    """Read specific page range from PDF"""
    with pdfplumber.open(pdf_path) as pdf:
        text = ""
        for i in range(start_page - 1, min(end_page, len(pdf.pages))):
            text += f"--- Page {i+1} ---\n"
            text += pdf.pages[i].extract_text() or ""
            text += "\n\n"
    return text

def read_pdf_by_section(pdf_path, section_name, structure):
    """Read specific section based on heading"""
    for i, item in enumerate(structure):
        if section_name.lower() in item['heading'].lower():
            start = item['page']
            end = structure[i+1]['page'] if i+1 < len(structure) else start + 5
            return read_pdf_section(pdf_path, start, end)
    return None

# Usage examples
# Read Abstract and Introduction (typically first 5 pages)
intro = read_pdf_section("paper.pdf", 1, 5)

# Read specific section
methodology = read_pdf_by_section("paper.pdf", "Methodology", structure)
```

### Step 3: Chunked Processing for Full Analysis

```python
def process_pdf_in_chunks(pdf_path, chunk_size=10):
    """Process large PDF in manageable chunks"""
    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        chunks = []

        for start in range(0, total_pages, chunk_size):
            end = min(start + chunk_size, total_pages)
            chunk_text = ""
            for i in range(start, end):
                chunk_text += pdf.pages[i].extract_text() or ""
            chunks.append({
                'pages': f"{start+1}-{end}",
                'text': chunk_text
            })

    return chunks

# Process each chunk sequentially
chunks = process_pdf_in_chunks("large_paper.pdf", chunk_size=10)
for chunk in chunks:
    print(f"Processing pages {chunk['pages']}...")
    # Analyze chunk['text'] here
```

### Academic Paper Quick Analysis Pattern

For research papers, prioritize these sections:
1. **Abstract** (Page 1) - Summary of findings
2. **Introduction** (Pages 1-3) - Context and motivation
3. **Conclusion** (Last 2-3 pages) - Key takeaways
4. **Figures/Tables** - Extract and analyze separately

```python
def quick_paper_analysis(pdf_path):
    """Fast analysis of academic paper key sections"""
    with pdfplumber.open(pdf_path) as pdf:
        total = len(pdf.pages)

        # Abstract + Introduction (first 3 pages)
        intro = "".join([pdf.pages[i].extract_text() or "" for i in range(min(3, total))])

        # Conclusion (last 3 pages)
        conclusion = "".join([pdf.pages[i].extract_text() or ""
                              for i in range(max(0, total-3), total)])

        return {
            'title': pdf.pages[0].extract_text()[:200] if pdf.pages else "",
            'intro': intro,
            'conclusion': conclusion,
            'total_pages': total
        }
```

## Quick Reference

| Task | Best Tool | Command/Code |
|------|-----------|--------------|
| **PDF → Markdown (LLM용 · 한국어 PDF 포함)** | **kordoc** | 위 CRITICAL 절의 줄 |
| Merge PDFs | pypdf | `writer.add_page(page)` |
| Split PDFs | pypdf | One page per file |
| Extract text | pdfplumber | `page.extract_text()` |
| Extract tables | pdfplumber | `page.extract_tables()` |
| Create PDFs | reportlab | Canvas or Platypus |
| Command line merge | qpdf | `qpdf --empty --pages ...` |
| OCR scanned PDFs | pytesseract | Convert to image first |
| Fill PDF forms | pdf-lib or pypdf (see forms.md) | See forms.md |
| **Large PDF (10MB+)** | **kordoc** | 같은 명령 — 쪽수·크기와 상관없이 한 번에 변환 |

## Next Steps

- For advanced pypdfium2 usage, see reference.md
- For JavaScript libraries (pdf-lib), see reference.md
- If you need to fill out a PDF form, follow the instructions in forms.md
- For troubleshooting guides, see reference.md

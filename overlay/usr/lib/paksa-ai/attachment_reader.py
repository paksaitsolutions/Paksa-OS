#!/usr/bin/python3
"""Bounded, text-only attachment reader. The desktop runs this inside Bubblewrap."""
import csv
import os
import re
import resource
import sys
import zipfile
import xml.etree.ElementTree as ET

MAX_FILE = 15 * 1024 * 1024
MAX_UNCOMPRESSED = 128 * 1024 * 1024
MAX_MEMBER = 32 * 1024 * 1024
ZIP_FORMATS = {".xlsx", ".xlsm", ".docx", ".pptx", ".odt", ".ott", ".ods", ".ots", ".odp", ".otp", ".odg", ".otg", ".odf"}


def _check_input(path, extension):
    if not os.path.isfile(path) or os.path.getsize(path) > MAX_FILE:
        raise ValueError("Choose a regular document smaller than 15 MB.")
    if extension in ZIP_FORMATS:
        with zipfile.ZipFile(path) as archive:
            members = archive.infolist()
            if (len(members) > 2000 or sum(m.file_size for m in members) > MAX_UNCOMPRESSED
                    or any(m.file_size > MAX_MEMBER or m.flag_bits & 1 for m in members)):
                raise ValueError("The document archive is too large or encrypted.")
            if len({m.filename for m in members}) != len(members):
                raise ValueError("The document archive has duplicate entries.")


def _extract_office_document(path):
    """Extract bounded, text-only context from common Microsoft and LibreOffice files."""
    extension = os.path.splitext(path)[1].lower()
    _check_input(path, extension)
    maximum_chars = 60000
    sections = []

    if extension in ('.xlsx', '.xlsm'):
        from openpyxl import load_workbook
        workbook = load_workbook(path, read_only=True, data_only=False, keep_links=False)
        try:
            for sheet in workbook.worksheets[:12]:
                sections.append('\n[Sheet: ' + sheet.title + ']')
                for row_number, row in enumerate(sheet.iter_rows(max_row=100, max_col=32, values_only=True), start=1):
                    values = [str(value)[:500] if value is not None else '' for value in row]
                    if any(values):
                        sections.append(str(row_number) + ': ' + ' | '.join(values))
                    if sum(map(len, sections)) >= maximum_chars:
                        break
                if sum(map(len, sections)) >= maximum_chars:
                    break
        finally:
            workbook.close()

    elif extension == '.docx':
        from docx import Document
        document = Document(path)
        for paragraph in document.paragraphs:
            if paragraph.text.strip():
                sections.append(paragraph.text)
            if sum(map(len, sections)) >= maximum_chars:
                break
        for table_index, table in enumerate(document.tables[:20], start=1):
            sections.append('\n[Table ' + str(table_index) + ']')
            for row in table.rows[:100]:
                sections.append(' | '.join(cell.text.replace('\n', ' ')[:500] for cell in row.cells))
                if sum(map(len, sections)) >= maximum_chars:
                    break
            if sum(map(len, sections)) >= maximum_chars:
                break

    elif extension == '.pptx':
        # Parse only slide XML; never extract archive paths or resolve external relationships.
        try:
            with zipfile.ZipFile(path, 'r') as archive:
                infos = archive.infolist()
                if len(infos) > 500:
                    raise ValueError('PowerPoint archive contains too many entries.')
                slide_names = sorted(
                    (info.filename for info in infos
                     if re.fullmatch(r'ppt/slides/slide[0-9]+\.xml', info.filename)),
                    key=lambda name: int(re.search(r'slide([0-9]+)\.xml$', name).group(1)),
                )[:80]
                for slide_number, name in enumerate(slide_names, start=1):
                    info = archive.getinfo(name)
                    if info.file_size > 10 * 1024 * 1024:
                        raise ValueError('A PowerPoint slide is too large to inspect safely.')
                    root = ET.fromstring(archive.read(info))
                    slide_text = [node.text or '' for node in root.iter()
                                  if node.tag.rsplit('}', 1)[-1] == 't']
                    text_value = '\n'.join(value.strip() for value in slide_text if value.strip())
                    if text_value:
                        sections.append('\n[Slide ' + str(slide_number) + ']')
                        sections.append(text_value)
                    if sum(map(len, sections)) >= maximum_chars:
                        break
        except (zipfile.BadZipFile, ET.ParseError) as exc:
            raise ValueError('The PowerPoint file is invalid or its slide content could not be read.') from exc

    elif extension in ('.odt', '.ott', '.ods', '.ots', '.odp', '.otp', '.odg', '.otg', '.odf'):
        # Read only the standard content.xml member; never extract archive paths.
        try:
            with zipfile.ZipFile(path, 'r') as archive:
                infos = archive.infolist()
                if len(infos) > 500:
                    raise ValueError('Office archive contains too many entries.')
                content_info = archive.getinfo('content.xml')
                if content_info.file_size > 20 * 1024 * 1024:
                    raise ValueError('Office document content is too large to inspect safely.')
                xml_data = archive.read(content_info)
            root = ET.fromstring(xml_data)
        except (zipfile.BadZipFile, KeyError, ET.ParseError) as exc:
            raise ValueError('The OpenDocument file is invalid or its content could not be read.') from exc

        # Preserve table and slide boundaries where present; text is treated as data.
        for element in root.iter():
            local_name = element.tag.rsplit('}', 1)[-1]
            if local_name in ('table', 'table-row', 'table-cell', 'table-column',
                              'page', 'frame', 'object', 'p', 'h'):
                text_value = ''.join(element.itertext()).strip()
                if text_value and local_name in ('table-row', 'p', 'h'):
                    sections.append(text_value[:2000])
                formula = next((value for key, value in element.attrib.items()
                                if key.rsplit('}', 1)[-1] == 'formula'), None)
                if formula and local_name == 'table-cell':
                    sections.append('[Formula] ' + formula[:1000])
                if sum(map(len, sections)) >= maximum_chars:
                    break

    elif extension in ('.fodt', '.fods', '.fodp', '.fodg'):
        try:
            if os.path.getsize(path) > 15 * 1024 * 1024:
                raise ValueError('Flat OpenDocument file exceeds the size limit.')
            root = ET.parse(path).getroot()
        except ET.ParseError as exc:
            raise ValueError('The flat OpenDocument file is not valid XML.') from exc
        for element in root.iter():
            local_name = element.tag.rsplit('}', 1)[-1]
            if local_name in ('table-row', 'p', 'h'):
                text_value = ''.join(element.itertext()).strip()
                if text_value:
                    sections.append(text_value[:2000])
            if local_name == 'table-cell':
                formula = next((value for key, value in element.attrib.items()
                                if key.rsplit('}', 1)[-1] == 'formula'), None)
                if formula:
                    sections.append('[Formula] ' + formula[:1000])
            if sum(map(len, sections)) >= maximum_chars:
                break

    elif extension in ('.csv', '.tsv'):
        delimiter = '\t' if extension == '.tsv' else ','
        with open(path, 'r', encoding='utf-8-sig', newline='') as source:
            for row_number, row in enumerate(csv.reader(source, delimiter=delimiter), start=1):
                sections.append(str(row_number) + ': ' + ' | '.join(cell[:500] for cell in row[:64]))
                if row_number >= 500 or sum(map(len, sections)) >= maximum_chars:
                    break

    else:
        raise ValueError('Choose a supported Excel, Word, PowerPoint, LibreOffice, Draw, Math, CSV or TSV file.')

    content = '\n'.join(sections).strip()
    if not content:
        raise ValueError('No readable text, formula or cell content was found in this document.')
    if len(content) > maximum_chars:
        content = content[:maximum_chars] + '\n[Content truncated at the Paksa AI extraction limit.]'
    return content


def _extract_pdf_document(path):
    _check_input(path, ".pdf")
    from pypdf import PdfReader
    reader = PdfReader(path)
    if reader.is_encrypted:
        raise ValueError("Encrypted PDFs are not supported. Save an unlocked copy first.")
    if len(reader.pages) > 100:
        raise ValueError("This version supports PDFs up to 100 pages.")
    parts, total = [], 0
    for number, page in enumerate(reader.pages, 1):
        content = page.extract_text() or ""
        if content:
            piece = f"\n[Page {number}]\n{content}"
            total += len(piece)
            if total > 120000: raise ValueError("Extracted PDF text exceeds 120,000 characters. Split the document.")
            parts.append(piece)
    if not parts: raise ValueError("No selectable text was found. Scanned PDFs need OCR.")
    return "".join(parts)


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("office", "pdf"):
        return 2
    # Limit parser resource consumption even when the compressed file looks small.
    resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024, 768 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 * 1024, 8 * 1024 * 1024))
    try:
        reader = _extract_pdf_document if sys.argv[1] == "pdf" else _extract_office_document
        print(reader(sys.argv[2]), end="")
    except Exception as e:
        print(str(e)[:500], file=sys.stderr); return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

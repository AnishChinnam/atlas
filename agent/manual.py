"""Local page-level retrieval over a trusted manual or screenshot."""
import argparse
import json
from functools import lru_cache
from pathlib import Path

from . import controls
from .library import search, verify_quotes


@lru_cache(maxsize=1)
def reader():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)


def ocr(image):
    result, _ = reader()(image.convert("RGB"))
    return " ".join(text for _, text, score in result or [] if score >= 0.7)


def extract(path):
    if path.stat().st_size > 12 * 1024**2:
        raise ValueError("Maximum input size is 12 MiB")
    if path.suffix.lower() in (".png", ".jpg", ".jpeg"):
        from PIL import Image
        with Image.open(path) as image:
            if image.width * image.height > 12_000_000:
                raise ValueError("Image exceeds 12 megapixels")
            yield ocr(image)
        return
    if path.suffix.lower() != ".pdf":
        raise ValueError("Choose PDF, PNG or JPEG")
    import pypdfium2 as pdf
    with pdf.PdfDocument(path) as doc:
        if len(doc) > 30:
            raise ValueError("Maximum 30 pages")
        for page in doc:
            try:
                text = page.get_textpage().get_text_bounded().strip()
                if not text or any(obj.type == pdf.raw.FPDF_PAGEOBJ_IMAGE
                                                        for obj in page.get_objects()):
                    bitmap = page.render(scale=min(2, 1800 / max(page.get_size())))
                    text += " " + ocr(bitmap.to_pil())
                yield text.strip()
            finally:
                page.close()


def lookup(path, question):
    controls.screen(question, question=True)
    controls.screen(path.name)
    pages = []
    for number, text in enumerate(extract(path), 1):
        controls.screen(text)
        if text:
            pages.append((f"{path.name} page {number}", text))
    hits = search(pages, question)
    if not hits:
        return {"answer": None, "citations": 0}
    answer = "\n".join(h["text"] + " [" + h["source"] + "]" for h in hits)
    verify_quotes(answer, hits, pages)
    return {"answer": answer, "citations": len(hits)}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path)
    cli.add_argument("question")
    args = cli.parse_args()
    print(json.dumps(lookup(args.path, args.question), ensure_ascii=False, indent=2))

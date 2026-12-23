import os
from pathlib import Path

OUT_DIR = Path("poc/team-b-cross-platform/tests/b02/local_b02_dataset")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def write_synthetic_pdf(out_path: Path, num_pages: int, w: int, h: int, embed_rotate: int = 0, include_text: bool = True):
    objects = []

    def add_obj(data: bytes) -> int:
        objects.append(data)
        return len(objects)

    add_obj(b"")  # 1: Catalog
    add_obj(b"")  # 2: Pages
    font_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    page_ids = []
    for p in range(1, num_pages + 1):
        img_data = os.urandom(w * h * 3)  # Dữ liệu RGB không nén để chốt dung lượng thực
        img_dict = (
            f"<< /Type /XObject /Subtype /Image /Width {w} /Height {h} "
            f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Length {len(img_data)} >>\nstream\n"
        ).encode("ascii") + img_data + b"\nendstream"
        img_id = add_obj(img_dict)

        parts = []
        if include_text:
            parts.append(
                f"BT /F1 18 Tf 50 780 Td (DocumentAssistant B02 Synthetic Benchmark - Page {p}/{num_pages}) Tj ET\n"
                f"BT /F1 12 Tf 50 740 Td (Retrieval-Augmented Generation combines parametric memory with external memory.) Tj ET\n"
                f"BT /F1 12 Tf 50 715 Td (Selectable text paragraph for coordinate fidelity and citation deep jump.) Tj ET\n"
            )
        parts.append("q 495 0 0 280 50 380 cm /Im0 Do Q\n")
        if include_text:
            parts.append(
                f"BT /F1 11 Tf 50 350 Td (Figure {p}: Synthetic raster block for PDF size calibration.) Tj ET\n"
            )
        content = "".join(parts).encode("ascii")
        c_dict = f"<< /Length {len(content)} >>\nstream\n".encode("ascii") + content + b"\nendstream"
        c_id = add_obj(c_dict)

        rot_entry = f" /Rotate {embed_rotate}" if embed_rotate else ""
        page_dict = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842]{rot_entry} "
            f"/Resources << /Font << /F1 {font_id} 0 R >> /XObject << /Im0 {img_id} 0 R >> >> "
            f"/Contents {c_id} 0 R >>"
        ).encode("ascii")
        page_ids.append(add_obj(page_dict))

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objects[1] = f"<< /Type /Pages /Kids [ {kids} ] /Count {len(page_ids)} >>".encode("ascii")

    buf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for idx, obj in enumerate(objects, start=1):
        offsets.append(len(buf))
        buf += f"{idx} 0 obj\n".encode("ascii") + obj + b"\nendobj\n"

    xref_pos = len(buf)
    buf += f"xref\n0 {len(objects) + 1}\n".encode("ascii")
    buf += b"0000000000 65535 f \n"
    for off in offsets[1:]:
        buf += f"{off:010d} 00000 n \n".encode("ascii")
    buf += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n"
    ).encode("ascii")
    out_path.write_bytes(buf)


if __name__ == "__main__":
    # 1. File ~20 MiB (20 trang x ~1 MiB RGB/trang) cho benchmark SLO-07
    write_synthetic_pdf(OUT_DIR / "01_synthetic_20mb_text.pdf", num_pages=20, w=600, h=580, embed_rotate=0, include_text=True)
    # 2. File có thuộc tính /Rotate 90 nhúng sẵn để test edge case xoay trang
    write_synthetic_pdf(OUT_DIR / "02_synthetic_rotated90.pdf", num_pages=2, w=300, h=200, embed_rotate=90, include_text=True)
    # 3. File mô phỏng scan (chỉ chứa ảnh, không có lớp text)
    write_synthetic_pdf(OUT_DIR / "03_synthetic_scan_no_ocr.pdf", num_pages=2, w=400, h=300, embed_rotate=0, include_text=False)
    print("Generated 3 synthetic PDFs in:", OUT_DIR.resolve())
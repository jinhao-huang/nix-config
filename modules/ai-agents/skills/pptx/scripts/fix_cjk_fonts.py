# /// script
# requires-python = ">=3.11"
# dependencies = ["lxml"]
# ///
"""Fix East Asian (<a:ea>) and Hans theme font bindings in a .pptx/.potx package.

Addresses two OOXML generator gaps that cause Chinese text to silently fall back
to SimSun or DengXian in PowerPoint:
  - python-pptx Font.name writes only <a:latin>, omitting <a:ea>.
  - PptxGenJS hard-codes Hans="等线" in ppt/theme/theme1.xml, writes no <a:ea>
    on chart titles/legends/axes/data labels, and mirrors Latin font names into
    <a:ea> when addText() sets a Latin fontFace.

Usage:
    uv run scripts/fix_cjk_fonts.py deck.pptx --ea "Source Han Sans SC"
    uv run scripts/fix_cjk_fonts.py deck.pptx --ea "Microsoft YaHei" --latin "Arial" --line-spacing 1.3 -o out.pptx
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path

from lxml import etree

A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
A = f"{{{A_NS}}}"

# ECMA-376 CT_TextCharacterProperties children that must appear after <a:ea>.
AFTER_EA = frozenset(
    {
        f"{A}cs",
        f"{A}sym",
        f"{A}hlinkClick",
        f"{A}hlinkMouseOver",
        f"{A}rtl",
        f"{A}extLst",
    }
)

# Common Latin-only typefaces that generators often mirror into <a:ea>.
LATIN_TYPEFACES = frozenset(
    {
        "aptos",
        "arial",
        "arial black",
        "arial narrow",
        "bookman old style",
        "caladea",
        "calibri",
        "calibri light",
        "cambria",
        "carlito",
        "century schoolbook",
        "consolas",
        "courier new",
        "garamond",
        "georgia",
        "helvetica",
        "helvetica neue",
        "impact",
        "inter",
        "jetbrains mono",
        "liberation mono",
        "liberation sans",
        "liberation serif",
        "palatino linotype",
        "segoe ui",
        "times new roman",
        "trebuchet ms",
        "verdana",
    }
)

RPR_TAGS = (f"{A}rPr", f"{A}defRPr", f"{A}endParaRPr")
TEXT_PART_RE = re.compile(
    r"^ppt/(?:slides/slide\d+|slideLayouts/slideLayout\d+|charts/chart\d+)\.xml$"
)
THEME_PART_RE = re.compile(r"^ppt/theme/theme\d+\.xml$")
CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\u3000-\u303f\uff00-\uffef]")


def _set_ea_on_rpr(
    rpr: etree._Element,
    ea_font: str,
    latin_font: str | None,
    force_ea: bool,
    force_latin: bool,
    has_cjk_sibling: bool,
) -> bool:
    changed = False
    latin = rpr.find(f"{A}latin")
    ea = rpr.find(f"{A}ea")

    if latin is not None and latin_font and force_latin:
        cur_lat = latin.get("typeface", "")
        if cur_lat not in ("+mj-lt", "+mn-lt") and cur_lat != latin_font:
            latin.set("typeface", latin_font)
            changed = True

    lat_val = latin.get("typeface", "") if latin is not None else ""
    if lat_val == "+mj-lt":
        target_ea = "+mj-ea"
    elif lat_val == "+mn-lt":
        target_ea = "+mn-ea"
    else:
        target_ea = ea_font

    should_set_ea = False
    if ea is None:
        if latin is not None or has_cjk_sibling:
            should_set_ea = True
    else:
        cur_ea = ea.get("typeface", "").strip()
        if (
            force_ea
            or not cur_ea
            or (lat_val in ("+mj-lt", "+mn-lt") and cur_ea != target_ea)
            or cur_ea.lower() in LATIN_TYPEFACES
            or (lat_val and cur_ea == lat_val and target_ea != cur_ea)
        ):
            should_set_ea = True

    if should_set_ea:
        if ea is None:
            ea = etree.Element(f"{A}ea")
            insert_idx = next(
                (i for i, child in enumerate(rpr) if child.tag in AFTER_EA),
                len(rpr),
            )
            rpr.insert(insert_idx, ea)
            ea.set("typeface", target_ea)
            changed = True
        elif ea.get("typeface") != target_ea:
            ea.set("typeface", target_ea)
            changed = True

    return changed


def _patch_theme_xml(
    data: bytes,
    ea_font: str,
    head_ea: str,
    latin_font: str | None,
    head_latin: str | None,
) -> tuple[bytes, bool]:
    parser = etree.XMLParser(resolve_entities=False, remove_blank_text=False)
    root = etree.fromstring(data, parser)
    changed = False

    for tag, target_ea, target_latin in (
        (f"{A}majorFont", head_ea, head_latin),
        (f"{A}minorFont", ea_font, latin_font),
    ):
        for collection in root.iter(tag):
            if target_latin:
                latin_el = collection.find(f"{A}latin")
                if latin_el is not None and latin_el.get("typeface") != target_latin:
                    latin_el.set("typeface", target_latin)
                    changed = True

            ea_el = collection.find(f"{A}ea")
            if ea_el is None:
                ea_el = etree.Element(f"{A}ea")
                latin_el = collection.find(f"{A}latin")
                idx = list(collection).index(latin_el) + 1 if latin_el is not None else 0
                collection.insert(idx, ea_el)
                ea_el.set("typeface", target_ea)
                changed = True
            elif ea_el.get("typeface") != target_ea:
                ea_el.set("typeface", target_ea)
                changed = True

            hans_el = None
            for font_el in collection.findall(f"{A}font"):
                if font_el.get("script") == "Hans":
                    hans_el = font_el
                    break
            if hans_el is None:
                hans_el = etree.Element(f"{A}font", script="Hans", typeface=target_ea)
                ext = collection.find(f"{A}extLst")
                idx = list(collection).index(ext) if ext is not None else len(collection)
                collection.insert(idx, hans_el)
                changed = True
            elif hans_el.get("typeface") != target_ea:
                hans_el.set("typeface", target_ea)
                changed = True

    if not changed:
        return data, False
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True), True


def _patch_text_xml(
    data: bytes,
    ea_font: str,
    latin_font: str | None,
    force_ea: bool,
    force_latin: bool,
    line_spacing: float | None,
    is_slide: bool,
) -> tuple[bytes, int, int]:
    parser = etree.XMLParser(resolve_entities=False, remove_blank_text=False)
    root = etree.fromstring(data, parser)
    rpr_updates = 0
    spacing_updates = 0

    for tag in RPR_TAGS:
        for rpr in root.iter(tag):
            parent = rpr.getparent()
            has_cjk = False
            if parent is not None and parent.tag == f"{A}r":
                t_el = parent.find(f"{A}t")
                if t_el is not None and t_el.text and CJK_RE.search(t_el.text):
                    has_cjk = True
            if _set_ea_on_rpr(rpr, ea_font, latin_font, force_ea, force_latin, has_cjk):
                rpr_updates += 1

    if line_spacing is not None and is_slide:
        spc_val = str(round(line_spacing * 100000))
        for para in root.iter(f"{A}p"):
            text_content = "".join(t.text or "" for t in para.iter(f"{A}t"))
            if not text_content.strip():
                continue
            ppr = para.find(f"{A}pPr")
            if ppr is None:
                ppr = etree.Element(f"{A}pPr")
                para.insert(0, ppr)
            if ppr.find(f"{A}lnSpc") is None:
                ln_spc = etree.Element(f"{A}lnSpc")
                etree.SubElement(ln_spc, f"{A}spcPct", val=spc_val)
                # In ECMA-376 CT_TextParagraphProperties, <a:lnSpc> is the first child.
                ppr.insert(0, ln_spc)
                spacing_updates += 1

    if rpr_updates == 0 and spacing_updates == 0:
        return data, 0, 0
    return (
        etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True),
        rpr_updates,
        spacing_updates,
    )


def fix_cjk_fonts(
    deck_path: Path,
    out_path: Path,
    ea_font: str,
    head_ea: str | None = None,
    latin_font: str | None = None,
    head_latin: str | None = None,
    force_ea: bool = False,
    force_latin: bool = False,
    line_spacing: float | None = None,
) -> dict[str, int]:
    head_ea = head_ea or ea_font
    head_latin = head_latin or latin_font
    stats = {"themes": 0, "parts": 0, "runs": 0, "paragraphs": 0}

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".fix_cjk_", suffix=out_path.suffix, dir=out_path.parent)
    os.close(fd)
    tmp_path = Path(tmp_name)

    try:
        with zipfile.ZipFile(deck_path, "r") as zin, zipfile.ZipFile(tmp_path, "w") as zout:
            for item in zin.infolist():
                if item.is_dir():
                    continue
                raw = zin.read(item.filename)
                updated = raw
                if THEME_PART_RE.match(item.filename):
                    updated, changed = _patch_theme_xml(
                        raw, ea_font, head_ea, latin_font, head_latin
                    )
                    if changed:
                        stats["themes"] += 1
                elif TEXT_PART_RE.match(item.filename):
                    is_slide = item.filename.startswith("ppt/slides/")
                    updated, runs, paras = _patch_text_xml(
                        raw,
                        ea_font,
                        latin_font,
                        force_ea,
                        force_latin,
                        line_spacing,
                        is_slide,
                    )
                    if runs or paras:
                        stats["parts"] += 1
                        stats["runs"] += runs
                        stats["paragraphs"] += paras

                info = zipfile.ZipInfo(item.filename, item.date_time)
                info.compress_type = item.compress_type
                info.external_attr = item.external_attr
                zout.writestr(info, updated)

        os.replace(tmp_path, out_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    return stats


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Patch OOXML theme and text/chart East Asian (<a:ea>) fonts in a .pptx/.potx."
    )
    parser.add_argument("deck", type=Path, help="Input .pptx or .potx file")
    parser.add_argument(
        "--ea",
        required=True,
        help='East Asian body font (e.g. "Source Han Sans SC", "Microsoft YaHei", "DengXian")',
    )
    parser.add_argument(
        "--head-ea",
        default=None,
        help="East Asian heading font for theme majorFont (defaults to --ea)",
    )
    parser.add_argument(
        "--latin",
        default=None,
        help='Optional Latin body font for theme minorFont (e.g. "Arial", "Calibri")',
    )
    parser.add_argument(
        "--head-latin",
        default=None,
        help="Optional Latin heading font for theme majorFont (defaults to --latin)",
    )
    parser.add_argument(
        "--force-ea",
        action="store_true",
        help="Overwrite explicit non-Latin <a:ea> typefaces too",
    )
    parser.add_argument(
        "--force-latin",
        action="store_true",
        help="Also rewrite explicit <a:latin> typefaces on runs/charts to --latin",
    )
    parser.add_argument(
        "--line-spacing",
        type=float,
        default=None,
        help="Optional explicit line spacing multiplier for slide paragraphs lacking <a:lnSpc> (e.g. 1.3)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Output path (default: rewrite input atomically in place)",
    )
    args = parser.parse_args()

    if not args.deck.is_file():
        print(f"Error: {args.deck} does not exist", file=sys.stderr)
        return 2
    if args.line_spacing is not None and not (0.8 <= args.line_spacing <= 3.0):
        print("Error: --line-spacing must be between 0.8 and 3.0", file=sys.stderr)
        return 2

    out = args.output or args.deck
    stats = fix_cjk_fonts(
        deck_path=args.deck,
        out_path=out,
        ea_font=args.ea,
        head_ea=args.head_ea,
        latin_font=args.latin,
        head_latin=args.head_latin,
        force_ea=args.force_ea,
        force_latin=args.force_latin,
        line_spacing=args.line_spacing,
    )
    print(
        f"Patched {out}: {stats['themes']} theme(s), {stats['parts']} slide/layout/chart part(s), "
        f"{stats['runs']} run font(s), {stats['paragraphs']} paragraph line-spacing rule(s)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

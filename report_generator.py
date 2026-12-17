import os
from fpdf import FPDF


def _safe_text(text):
    """Sanitize Unicode punctuation so built-in FPDF latin-1 fonts never crash."""
    if not isinstance(text, str):
        text = str(text)
    replacements = {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u2026": "...",
        "\u2022": "-",
        "\u00a0": " ",
    }
    for bad, good in replacements.items():
        text = text.replace(bad, good)
    return text.encode("latin-1", "replace").decode("latin-1")


def create_report(analysis_result, output_path="analysis_report.pdf"):
    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)

    # Cover page
    pdf.add_page()
    pdf.set_font("Arial", "B", 24)
    pdf.ln(40)
    pdf.cell(0, 12, "AI Video Analysis Report", ln=True, align="C")
    pdf.set_font("Arial", "", 14)
    pdf.set_text_color(120, 120, 120)
    pdf.ln(5)
    pdf.cell(0, 8, f"Total scenes analyzed: {len(analysis_result)}", ln=True, align="C")
    pdf.set_text_color(0, 0, 0)

    # One page per scene
    for result in analysis_result:
        pdf.add_page()
        scene_num = result.get("scene_number", "?")

        # Scene header
        pdf.set_font("Arial", "B", 16)
        pdf.set_fill_color(30, 30, 30)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(0, 10, f"  Scene {scene_num}", ln=True, fill=True)
        pdf.set_text_color(0, 0, 0)
        pdf.ln(3)

        # Keyframe image (capped in height so portrait 9:16 frames never overflow A4)
        image_path = result.get("image_path", "")
        if image_path and os.path.exists(image_path):
            pdf.image(image_path, x=10, w=190, h=110, keep_aspect_ratio=True)
            pdf.ln(5)

        # Scene description
        # Scene description
        pdf.set_font("Arial", "B", 11)
        pdf.cell(0, 7, "Scene Description:", ln=True)
        pdf.set_font("Arial", "", 10)
        description = _safe_text(result.get("scene_description", "No description available."))
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(pdf.epw, 6, description)
        pdf.ln(3)

        # Mood
        pdf.set_font("Arial", "B", 11)
        pdf.cell(40, 7, "Mood Detected:", ln=False)
        pdf.set_font("Arial", "", 11)
        mood = _safe_text(result.get("mood", "unknown")).upper()
        pdf.cell(0, 7, mood, ln=True)
        pdf.ln(2)

        # Issues (using multi_cell so long lines wrap cleanly)
        # Issues (reset X and use full printable width pdf.epw)
        issues = result.get("issues", [])
        if issues:
            pdf.set_font("Arial", "B", 11)
            pdf.cell(0, 7, "Issues Found:", ln=True)
            pdf.set_font("Arial", "", 10)
            for issue in issues:
                pdf.set_x(pdf.l_margin)
                pdf.multi_cell(pdf.epw, 6, f"- {_safe_text(issue)}")
            pdf.ln(2)

        # Director's note
        note = result.get("director_note", "")
        if note:
            pdf.set_font("Arial", "B", 11)
            pdf.cell(0, 7, "Director's Note:", ln=True)
            pdf.set_font("Arial", "I", 10)
            pdf.set_text_color(60, 60, 150)
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(pdf.epw, 6, f'"{_safe_text(note)}"')
            pdf.set_text_color(0, 0, 0)
            pdf.ln(3)

        # Adjustments applied
        adjustments = result.get("adjustments", {})
        if adjustments:
            pdf.set_font("Arial", "B", 11)
            pdf.cell(0, 7, "Color Grading Applied:", ln=True)
            pdf.set_font("Arial", "", 10)

            brightness = adjustments.get("brightness", 0)
            contrast = adjustments.get("contrast", 0)
            saturation = adjustments.get("saturation", 1.0)
            color_temp = _safe_text(adjustments.get("color_temp", "neutral"))
            lut = _safe_text(adjustments.get("lut", "none"))

            pdf.cell(0, 6, f"  Brightness: {'+' if brightness > 0 else ''}{brightness}", ln=True)
            pdf.cell(0, 6, f"  Contrast:   {'+' if contrast > 0 else ''}{contrast}", ln=True)
            pdf.cell(0, 6, f"  Saturation: {saturation}x", ln=True)
            pdf.cell(0, 6, f"  Color Temp: {color_temp.capitalize()}", ln=True)
            pdf.cell(0, 6, f"  LUT Style:  {lut.replace('_', ' ').title()}", ln=True)

    pdf.output(output_path)
    print(f"PDF report saved to: {output_path}")
    return output_path
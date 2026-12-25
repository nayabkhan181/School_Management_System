from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_marksheet_pdf(school_name, student, examination, marks_qs):
    """Generate an official Student Marksheet PDF using ReportLab."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=0.6 * inch, bottomMargin=0.6 * inch)
    styles = getSampleStyleSheet()
    elements = []

    title_style = ParagraphStyle('Title', parent=styles['Heading1'], alignment=1, textColor=colors.HexColor('#1e1b4b'))
    sub_style = ParagraphStyle('Sub', parent=styles['Normal'], alignment=1, textColor=colors.HexColor('#475569'))

    elements.append(Paragraph(school_name, title_style))
    elements.append(Paragraph(f"Official Academic Marksheet - {examination.name}", sub_style))
    elements.append(Spacer(1, 16))

    info_data = [
        ['Student Name:', student.user.get_full_name() or student.user.username, 'Admission No:', student.admission_number],
        ['Father Name:', student.father_name, 'Class / Section:', f"{student.academic_class or '-'} / {student.section.name if student.section else '-'}"],
    ]
    info_table = Table(info_data, colWidths=[1.3 * inch, 2.2 * inch, 1.3 * inch, 2.0 * inch])
    info_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f1f5f9')),
        ('BACKGROUND', (2, 0), (2, -1), colors.HexColor('#f1f5f9')),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (2, 0), (2, -1), 'Helvetica-Bold'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(info_table)
    elements.append(Spacer(1, 18))

    rows = [['Subject', 'Max Marks', 'Obtained Marks', 'Percentage', 'Grade']]
    total_max = 0.0
    total_obt = 0.0
    for m in marks_qs:
        total_max += float(m.max_marks)
        total_obt += float(m.obtained_marks)
        rows.append([m.subject.name, f"{m.max_marks}", f"{m.obtained_marks}", f"{m.percentage}%", m.grade])

    overall_pct = round((total_obt / total_max) * 100, 2) if total_max > 0 else 0.0
    overall_grade = 'A+' if overall_pct >= 90 else 'A' if overall_pct >= 80 else 'B' if overall_pct >= 70 else 'C' if overall_pct >= 60 else 'D' if overall_pct >= 50 else 'F'
    rows.append(['TOTAL / OVERALL', f"{total_max:.2f}", f"{total_obt:.2f}", f"{overall_pct}%", overall_grade])

    marks_table = Table(rows, colWidths=[2.4 * inch, 1.1 * inch, 1.2 * inch, 1.1 * inch, 1.0 * inch])
    marks_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e1b4b')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#e0e7ff')),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('PADDING', (0, 0), (-1, -1), 7),
    ]))
    elements.append(marks_table)
    doc.build(elements)
    buffer.seek(0)
    return buffer


def generate_fee_receipt_pdf(school_name, payment):
    """Generate an official Fee Receipt PDF using ReportLab."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=0.7 * inch)
    styles = getSampleStyleSheet()
    elements = []

    title_style = ParagraphStyle('Title', parent=styles['Heading1'], alignment=1, textColor=colors.HexColor('#0f172a'))
    elements.append(Paragraph(school_name, title_style))
    elements.append(Paragraph("OFFICIAL FEE PAYMENT RECEIPT", ParagraphStyle('Sub', parent=styles['Normal'], alignment=1)))
    elements.append(Spacer(1, 20))

    fee = payment.fee
    student = fee.student
    data = [
        ['Receipt Number:', payment.receipt_number],
        ['Payment Date:', payment.paid_at.strftime('%Y-%m-%d %H:%M')],
        ['Student Name:', student.user.get_full_name() or student.user.username],
        ['Admission No:', student.admission_number],
        ['Class:', str(student.academic_class or '-')],
        ['Fee Title / Month:', f"{fee.title} ({fee.billing_month})"],
        ['Amount Paid:', f"${payment.amount:.2f}"],
        ['Payment Method:', payment.payment_method],
        ['Remaining Balance:', f"${fee.balance:.2f}"],
        ['Fee Status:', fee.get_status_display()],
    ]
    tbl = Table(data, colWidths=[2.2 * inch, 4.2 * inch])
    tbl.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f1f5f9')),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('PADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(tbl)
    doc.build(elements)
    buffer.seek(0)
    return buffer


def generate_exam_paper_pdf(paper):
    """Generate a printable Examination Question Paper PDF using ReportLab."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=0.5 * inch, bottomMargin=0.5 * inch)
    styles = getSampleStyleSheet()
    elements = []

    hdr_style = ParagraphStyle('Hdr', parent=styles['Heading1'], alignment=1, fontSize=16)
    sub_style = ParagraphStyle('Sub', parent=styles['Heading3'], alignment=1, fontSize=12)
    meta_style = ParagraphStyle('Meta', parent=styles['Normal'], alignment=1, fontSize=10)

    elements.append(Paragraph(paper.school_name, hdr_style))
    elements.append(Paragraph(paper.exam_title, sub_style))
    elements.append(Paragraph(
        f"Class: {paper.academic_class.name} | Subject: {paper.subject.name} | Total Marks: {paper.total_marks} | Duration: {paper.duration}",
        meta_style,
    ))
    elements.append(Spacer(1, 10))
    if paper.instructions:
        elements.append(Paragraph(f"<b>Instructions:</b> {paper.instructions}", styles['Normal']))
        elements.append(Spacer(1, 12))

    questions = paper.questions.all()
    for section_type, label in [('MCQ', 'Section A: Multiple Choice Questions'), ('SHORT', 'Section B: Short Answer Questions'), ('LONG', 'Section C: Long Answer Questions')]:
        sec_qs = [q for q in questions if q.question_type == section_type]
        if not sec_qs:
            continue
        elements.append(Paragraph(f"<b>{label}</b>", styles['Heading3']))
        elements.append(Spacer(1, 6))
        for idx, q in enumerate(sec_qs, start=1):
            elements.append(Paragraph(f"<b>Q{idx}.</b> {q.question_text} <i>({q.marks} Marks)</i>", styles['Normal']))
            if section_type == 'MCQ':
                opts = []
                if q.option_a:
                    opts.append(f"(A) {q.option_a}")
                if q.option_b:
                    opts.append(f"(B) {q.option_b}")
                if q.option_c:
                    opts.append(f"(C) {q.option_c}")
                if q.option_d:
                    opts.append(f"(D) {q.option_d}")
                if opts:
                    elements.append(Paragraph("&nbsp;&nbsp;&nbsp;&nbsp;" + " &nbsp;&nbsp; ".join(opts), styles['Normal']))
            elements.append(Spacer(1, 8))

    doc.build(elements)
    buffer.seek(0)
    return buffer

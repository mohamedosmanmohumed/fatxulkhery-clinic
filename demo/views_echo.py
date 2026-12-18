from django.shortcuts import render, get_object_or_404, redirect

from django.http import HttpResponse

from django.http import JsonResponse

from django.urls import reverse

from django.conf import settings

from django.utils import timezone

from django.utils.text import slugify

from django.db.models import Q, Count

from django.utils.dateparse import parse_date

from django.contrib import messages

from .models import PatientReport

from .forms import PatientReportForm

import zipfile

import json

from django.core.management import call_command

from django.http import FileResponse

from django.conf import settings

import io

import os

import datetime



# PDF generation

from reportlab.pdfgen import canvas

from reportlab.lib.pagesizes import A4

from reportlab.lib.units import mm

from reportlab.lib import colors

from reportlab.lib.utils import ImageReader

from reportlab.pdfbase import pdfmetrics

from reportlab.pdfbase.ttfonts import TTFont

import os

from io import BytesIO

try:

    from PIL import Image

except Exception:

    Image = None





def index(request):

    return redirect('demo:report_list')





def report_list(request):

    # Get all reports for statistics

    all_reports = PatientReport.objects.all()

    

    # Calculate statistics

    total_reports = all_reports.count()

    today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    today_reports = all_reports.filter(created_at__gte=today_start).count()

    

    # Get gender distribution

    total_male = all_reports.filter(gender='M').count()

    total_female = all_reports.filter(gender='F').count()

    

    # Group patients by name and phone, showing only the latest report for each unique patient
    latest_reports = {}

    for r in PatientReport.objects.order_by('-created_at'):
        key = (r.patient_name or '').lower() + (r.phone or '')
        if key not in latest_reports:
            latest_reports[key] = r

    patients = list(latest_reports.values())



    # Filters from query params

    q = (request.GET.get('q') or '').strip()

    gender = (request.GET.get('gender') or '').strip()

    min_ef = request.GET.get('min_ef')

    max_ef = request.GET.get('max_ef')

    start_date = request.GET.get('start_date')

    end_date = request.GET.get('end_date')

    min_lvdd = request.GET.get('min_lvdd')

    max_lvdd = request.GET.get('max_lvdd')

    order = request.GET.get('order') or 'newest'



    def match(r):

        if q:

            qq = q.lower()

            if not (

                (r.patient_name or '').lower().find(qq) != -1 or

                (r.reg_no or '').lower().find(qq) != -1 or

                (r.phone or '').lower().find(qq) != -1 or

                (r.ref_doctor or '').lower().find(qq) != -1 or

                (r.comment or '').lower().find(qq) != -1 or

                (r.conclusion or '').lower().find(qq) != -1

            ):

                return False

        if gender in ('M', 'F') and r.gender != gender:

            return False

        try:

            if min_ef not in (None, '') and r.ef_percent < int(min_ef):

                return False

        except ValueError:

            pass

        try:

            if max_ef not in (None, '') and r.ef_percent > int(max_ef):

                return False

        except ValueError:

            pass

        try:

            if min_lvdd not in (None, '') and r.lvdd < int(min_lvdd):

                return False

        except ValueError:

            pass

        try:

            if max_lvdd not in (None, '') and r.lvdd > int(max_lvdd):

                return False

        except ValueError:

            pass

        # Date range by date component

        sd = parse_date(start_date) if start_date else None

        ed = parse_date(end_date) if end_date else None

        if sd and r.created_at.date() < sd:

            return False

        if ed and r.created_at.date() > ed:

            return False

        return True



    patients = [r for r in patients if match(r)]



    # Ordering

    if order == 'oldest':

        patients.sort(key=lambda r: r.created_at)

    elif order == 'ef_high':

        patients.sort(key=lambda r: (r.ef_percent, r.created_at), reverse=True)

    elif order == 'ef_low':

        patients.sort(key=lambda r: (r.ef_percent, r.created_at))

    else:  # newest

        patients.sort(key=lambda r: r.created_at, reverse=True)



    # Dashboard Stats - based on filtered results
    # Apply filters to all reports first
    filtered_reports = [r for r in all_reports if match(r)]
    total_reports = len(filtered_reports)
    # Total patients (unique patients, deduplicated)
    total_patients = len(patients)
    today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    today_reports = len([r for r in filtered_reports if r.created_at >= today_start])
    total_male = len([r for r in patients if r.gender == 'M'])
    total_female = len([r for r in patients if r.gender == 'F'])



    return render(request, 'report/report_list.html', {

        'patients': patients,

        'q': q,

        'order_f': order,

        'start_date_f': start_date or '',

        'end_date_f': end_date or '',

        'min_ef_f': min_ef or '',

        'max_ef_f': max_ef or '',

        'min_lvdd_f': min_lvdd or '',

        'max_lvdd_f': max_lvdd or '',

        'total_reports': total_reports,

        'total_patients': total_patients,

        'today_reports': today_reports,

        'total_male': total_male,

        'total_female': total_female,

    })





def report_create(request):

    if request.method == 'POST':

        # Preview mode: return auto-generated narratives without saving

        if request.POST.get('__preview__') == '1':

            temp = PatientReport(**{

                'patient_name': request.POST.get('patient_name') or '',

                'reg_no': request.POST.get('reg_no') or '',

                'gender': request.POST.get('gender') or 'M',

                'ref_doctor': request.POST.get('ref_doctor') or '',

                'clinic_name': request.POST.get('clinic_name') or '',

                'location': request.POST.get('location') or '',

                'ivsdd': int(request.POST.get('ivsdd') or 0),

                'ivssd': int(request.POST.get('ivssd') or 0),

                'lvdd': int(request.POST.get('lvdd') or 0),

                'lvsd': int(request.POST.get('lvsd') or 0),

                'lvpwdd': int(request.POST.get('lvpwdd') or 0),

                'lpwsd': int(request.POST.get('lpwsd') or 0),

                'ef_percent': int(request.POST.get('ef_percent') or 0),

                'aod': int(request.POST.get('aod') or 0),

                'lad': int(request.POST.get('lad') or 0),

                'rad': int(request.POST.get('rad') or 0),

                'rvd': int(request.POST.get('rvd') or 0),

                'tapse': int(request.POST.get('tapse') or 0),

            })

            comment = temp.generate_comment()

            conclusion = temp.generate_conclusion()

            return JsonResponse({'comment': comment, 'conclusion': conclusion})

        

        form = PatientReportForm(request.POST)

        if form.is_valid():

            report = form.save()

            

            # Check if this is a print confirmation response

            if request.POST.get('print_confirmation'):

                if request.POST.get('print_confirmation') == 'yes':
                    # Auto-print and redirect to detail
                    return redirect(f'/echo/report/{report.pk}/?auto_print=true')
                else:
                    # Don't print, redirect to create form for new patient
                    messages.success(request, f'Report for {report.patient_name} saved successfully!')
                    return redirect('demo:report_create')
            else:
                # Redirect directly to report PDF page
                messages.success(request, f'Report for {report.patient_name} saved successfully!')
                return redirect('demo:report_pdf', pk=report.pk)

    else:
        # Allow prefill from query params to easily add follow-up report for same patient
        initial = {
            'patient_name': request.GET.get('patient_name', ''),
            'reg_no': request.GET.get('reg_no', ''),
            'phone': request.GET.get('phone', ''),
            'ref_doctor': request.GET.get('ref_doctor', 'Dr. Hussein M. Mohamed'),
            'clinic_name': request.GET.get('clinic_name', 'Fathul Khair Clinic'),
            'location': request.GET.get('location', 'Hargeisa, Somaliland'),
        }

        form = PatientReportForm(initial=initial)

    return render(request, 'report/report_form.html', {'form': form, 'title': 'Create Report'})

def report_detail(request, pk):

    report = get_object_or_404(PatientReport, pk=pk)

    return render(request, 'report/report_detail.html', {'r': report})





def report_update(request, pk):

    report = get_object_or_404(PatientReport, pk=pk)

    if request.method == 'POST':

        # Preview mode for update view as well

        if request.POST.get('__preview__') == '1':

            temp = PatientReport(**{

                'patient_name': request.POST.get('patient_name') or '',

                'reg_no': request.POST.get('reg_no') or '',

                'gender': request.POST.get('gender') or report.gender or 'M',

                'ref_doctor': request.POST.get('ref_doctor') or '',

                'clinic_name': request.POST.get('clinic_name') or '',

                'location': request.POST.get('location') or '',

                'ivsdd': int(request.POST.get('ivsdd') or 0),

                'ivssd': int(request.POST.get('ivssd') or 0),

                'lvdd': int(request.POST.get('lvdd') or 0),

                'lvsd': int(request.POST.get('lvsd') or 0),

                'lvpwdd': int(request.POST.get('lvpwdd') or 0),

                'lpwsd': int(request.POST.get('lpwsd') or 0),

                'ef_percent': int(request.POST.get('ef_percent') or 0),

                'aod': int(request.POST.get('aod') or 0),

                'lad': int(request.POST.get('lad') or 0),

                'rad': int(request.POST.get('rad') or 0),

                'rvd': int(request.POST.get('rvd') or 0),

                'tapse': int(request.POST.get('tapse') or 0),

            })

            comment = temp.generate_comment()

            conclusion = temp.generate_conclusion()

            return JsonResponse({'comment': comment, 'conclusion': conclusion})

        form = PatientReportForm(request.POST, instance=report)

        if form.is_valid():

            report = form.save()

            

            # Check if this is a print confirmation response

            if request.POST.get('print_confirmation'):

                if request.POST.get('print_confirmation') == 'yes':

                    # Auto-print and redirect to detail

                    return redirect(f'/echo/report/{report.pk}/?auto_print=true')

                else:

                    # Don't print, redirect to report detail
                    messages.success(request, f'Report for {report.patient_name} updated successfully!')
                    return redirect('demo:report_list')

            else:

                # Redirect directly to report PDF page
                messages.success(request, f'Report for {report.patient_name} updated successfully!')
                return redirect('demo:report_pdf', pk=report.pk)

    else:

        form = PatientReportForm(instance=report)

    return render(request, 'report/report_form.html', {'form': form, 'title': 'Update Report'})





def report_delete(request, pk):

    report = get_object_or_404(PatientReport, pk=pk)

    if request.method == 'POST':

        report.delete()

        return redirect('demo:report_list')

    return render(request, 'report/report_confirm_delete.html', {'r': report})


def report_print_page(request, pk):
    r = get_object_or_404(PatientReport, pk=pk)
    pdf_url = reverse('demo:report_pdf', args=[r.pk])
    return render(request, 'report/report_print_page.html', {'r': r, 'pdf_url': pdf_url})





def patient_reports(request, reg_no):

    """Chooser page: list all reports for a given patient registration number."""

    # Get the first report for this reg_no to identify the patient

    first_report = PatientReport.objects.filter(reg_no=reg_no).first()

    if not first_report:

        return redirect('demo:report_list')

    

    # Find all reports for this patient by name and phone

    qs = PatientReport.objects.filter(

        patient_name=first_report.patient_name,

        phone=first_report.phone

    )



    # Filters from query params

    q = (request.GET.get('q') or '').strip()

    gender = (request.GET.get('gender') or '').strip()

    min_ef = request.GET.get('min_ef')

    max_ef = request.GET.get('max_ef')

    start_date = request.GET.get('start_date')  # YYYY-MM-DD

    end_date = request.GET.get('end_date')      # YYYY-MM-DD

    min_lvdd = request.GET.get('min_lvdd')

    max_lvdd = request.GET.get('max_lvdd')

    order = request.GET.get('order') or 'newest'



    if q:

        qs = qs.filter(

            Q(phone__icontains=q) |

            Q(ref_doctor__icontains=q) |

            Q(comment__icontains=q) |

            Q(conclusion__icontains=q)

        )

    if gender in ('M', 'F'):

        qs = qs.filter(gender=gender)

    try:

        if min_ef not in (None, ''):

            qs = qs.filter(ef_percent__gte=int(min_ef))

    except ValueError:

        pass

    try:

        if max_ef not in (None, ''):

            qs = qs.filter(ef_percent__lte=int(max_ef))

    except ValueError:

        pass

    try:

        if min_lvdd not in (None, ''):

            qs = qs.filter(lvdd__gte=int(min_lvdd))

    except ValueError:

        pass

    try:

        if max_lvdd not in (None, ''):

            qs = qs.filter(lvdd__lte=int(max_lvdd))

    except ValueError:

        pass



    # Date range on created_at (date component)

    sd = parse_date(start_date) if start_date else None

    ed = parse_date(end_date) if end_date else None

    if sd:

        qs = qs.filter(created_at__date__gte=sd)

    if ed:

        qs = qs.filter(created_at__date__lte=ed)



    # Ordering

    if order == 'oldest':

        qs = qs.order_by('created_at')

    elif order == 'ef_high':

        qs = qs.order_by('-ef_percent', '-created_at')

    elif order == 'ef_low':

        qs = qs.order_by('ef_percent', '-created_at')

    else:  # newest

        qs = qs.order_by('-created_at')



    if not qs.exists():

        # If no reports for this reg_no at all, go back to list

        if not PatientReport.objects.filter(reg_no=reg_no).exists():

            return redirect('demo:report_list')



    first = PatientReport.objects.filter(reg_no=reg_no).order_by('-created_at').first()

    patient_name = first.patient_name if first else ''

    patient_phone = first.phone if first else ''



    return render(request, 'report/patient_reports.html', {

        'reg_no': reg_no,

        'patient_name': patient_name,

        'phone': patient_phone,

        'reports': qs,

        # Echo filters back to template

        'q': q,

        'gender_f': gender,

        'min_ef_f': min_ef or '',

        'max_ef_f': max_ef or '',

        'start_date_f': start_date or '',

        'end_date_f': end_date or '',

        'min_lvdd_f': min_lvdd or '',

        'max_lvdd_f': max_lvdd or '',

        'order_f': order,

    })





def report_pdf(request, pk):

    r = get_object_or_404(PatientReport, pk=pk)

    response = HttpResponse(content_type='application/pdf')

    safe_name = slugify(r.patient_name) if r.patient_name else f"report-{r.pk}"

    # Serve inline so browser shows built-in PDF viewer (with download/print controls)

    response['Content-Disposition'] = f'inline; filename="{safe_name}.pdf"'

    

    # Check if auto-print is requested

    auto_print = request.GET.get('auto_print', 'false') == 'true'

    

    # If auto-print is requested, render dedicated print template
    if auto_print:
        pdf_url = reverse('demo:report_pdf', args=[r.pk])
        return render(request, 'report/auto_print_pdf.html', {'pdf_url': pdf_url, 'report': r})



    p = canvas.Canvas(response, pagesize=A4)

    width, height = A4



    # Try to register Lucida Bright family from Windows fonts (fallback to Times if missing)

    FONT_REG, FONT_BOLD, FONT_ITALIC, FONT_BOLDITALIC = 'Times-Roman', 'Times-Bold', 'Times-Italic', 'Times-BoldItalic'

    try:

        win_fonts = os.path.join('C:\\Windows', 'Fonts')

        lucida_map = {

            'LucidaBright': os.path.join(win_fonts, 'LBRITE.TTF'),

            'LucidaBright-Bold': os.path.join(win_fonts, 'LBRITB.TTF'),

            'LucidaBright-Italic': os.path.join(win_fonts, 'LBRITI.TTF'),

            'LucidaBright-BoldItalic': os.path.join(win_fonts, 'LBRITBI.TTF'),

        }

        # Register if files exist and not already registered

        for name, path in lucida_map.items():

            if os.path.exists(path) and name not in pdfmetrics.getRegisteredFontNames():

                pdfmetrics.registerFont(TTFont(name, path))

        if all(n in pdfmetrics.getRegisteredFontNames() for n in lucida_map.keys()):

            FONT_REG, FONT_BOLD, FONT_ITALIC, FONT_BOLDITALIC = (

                'LucidaBright', 'LucidaBright-Bold', 'LucidaBright-Italic', 'LucidaBright-BoldItalic')

    except Exception:

        pass



    # Margins (Step 1): 18 mm on all sides

    margin = 18 * mm

    left, right = margin, width - margin

    top = height - margin

    line_height = 14

    p.setLineWidth(0.5)



    # No full-page border per spec

    p.setStrokeColor(colors.black)



    # Logos

    primary_logo = os.path.join(settings.BASE_DIR, 'clinic', 'docs', 'logo.jpg')

    fallback_logo = os.path.join(settings.BASE_DIR, 'clinic', 'docs', '18cf4a27-b7d4-40d1-a5b3-f3b12c245805.jpg')

    logo_path = primary_logo if os.path.exists(primary_logo) else fallback_logo

    logo_reader = ImageReader(logo_path) if os.path.exists(logo_path) else None



    # Watermark (Step 5): larger, faint, centered behind content

    if logo_reader:

        content_w = right - left

        wm_w = content_w * 0.82

        wm_h = wm_w * 0.75

        wm_x = (width - wm_w) / 2

        # center vertically within content area with slight downward offset

        content_h = top - margin

        wm_y = margin + (content_h - wm_h) / 2 - 8 * mm

        p.saveState()

        try:

            p.setFillAlpha(0.08)

        except Exception:

            pass

        p.drawImage(logo_reader, wm_x, wm_y, wm_w, wm_h, preserveAspectRatio=True, mask='auto')

        p.restoreState()



    # Clean header: dual logos flanking centered title + subtle hairline rule

    if logo_reader:

        logo_w, logo_h = 24 * mm, 24 * mm

        header_y = top - logo_h + 2 * mm

        p.drawImage(logo_reader, left, header_y, logo_w, logo_h, preserveAspectRatio=True, mask='auto')

        p.drawImage(logo_reader, right - logo_w, header_y, logo_w, logo_h, preserveAspectRatio=True, mask='auto')

    p.setFont('Helvetica-Bold', 18)

    p.drawCentredString((left + right) / 2, top - 6 * mm, (r.clinic_name or 'FATHUL KHAIR CLINIC').upper())

    p.setFont('Helvetica', 12)

    p.setFillColor(colors.black)

    p.drawCentredString((left + right) / 2, top - 12 * mm, (r.location or 'HARGEISA SOMALILAND').upper())

    p.setStrokeColor(colors.black)



    # Personal info card with title strip

    box_top = top - 21 * mm - 8 * mm

    box_h = 32 * mm

    p.setLineWidth(1.0)

    p.roundRect(left, box_top - box_h, right - left, box_h, 4 * mm, stroke=1, fill=0)

    # Title strip

    p.saveState()

    try:

        p.setFillColorRGB(0.93, 0.93, 0.95)

    except Exception:

        pass

    title_strip_h = 9 * mm

    p.rect(left, box_top - title_strip_h, right - left, title_strip_h, stroke=0, fill=1)

    p.setFillColor(colors.black)

    p.setFont('Helvetica-Bold', 13)

    # Title centered inside the strip

    title_y = box_top - (title_strip_h / 2) + 1.2 * mm

    p.drawCentredString(width / 2, title_y, 'ECHOCARDIOGRAPHIC REPORT')

    # Date inside the strip, right-aligned

    report_date = timezone.localtime(r.created_at).strftime('%d/%m/%Y') if r.created_at else ''

    p.setFont('Times-Bold', 10.5)

    p.drawRightString(right - 4 * mm, title_y, f'Date: {report_date}')

    p.restoreState()

    divider_y = box_top - title_strip_h



    # Three lines: labels regular, values bold, no dots

    patient_name_val = (r.patient_name or '').upper()

    # Format Reg No with comma separators when purely numeric

    raw_reg = (r.reg_no or '').replace(' ', '')

    if raw_reg.isdigit():

        reg_no_val = f"{int(raw_reg):,}"

    else:

        reg_no_val = (r.reg_no or '')

    # Normalize doctor name to 'Dr. Title Case'

    _doc = (r.ref_doctor or '').strip()

    _low = _doc.lower()

    if _low.startswith('dr'):

        # remove possible prefixes like 'dr', 'dr.', 'dr-'

        _doc = _low

        for prefix in ['dr.', 'dr-', 'dr ' , 'dr']:

            if _doc.startswith(prefix):

                _doc = _doc[len(prefix):]

                break

        _doc = _doc.strip()

    # replace hyphens with spaces and title-case

    _doc = _doc.replace('-', ' ')

    _doc_tc = ' '.join(w.capitalize() for w in _doc.split())

    doctor_name_val = f"Dr. {_doc_tc}" if _doc_tc else 'Dr.'



    text_y = divider_y - 13

    def draw_label_value(label, value, bold_value=True, left_pad_mm=7, line_gap=16):

        nonlocal text_y

        p.setFont(FONT_REG, 12)

        left_x = left + left_pad_mm * mm

        p.drawString(left_x, text_y, label)

        x = left_x + pdfmetrics.stringWidth(label, FONT_REG, 12)

        p.setFont(FONT_BOLD, 12) if bold_value else p.setFont(FONT_REG, 12)

        p.drawString(x, text_y, value or '')

        text_y -= line_gap



    draw_label_value('Patient Name: ', patient_name_val, bold_value=True)

    draw_label_value('Reg No: ', reg_no_val, bold_value=True)

    # Phone and Gender removed per request

    draw_label_value('Ref Doctor:', doctor_name_val, bold_value=True, line_gap=0)



    # Continue content after the box

    y = (box_top - box_h)



    # Echocardiographic Measurements table (clean grid)

    rows = [

        ('IVSDD', f"{r.ivsdd:02d} mm", 'EF %', f"{r.ef_percent:02d} %"),

        ('IVSSD', f"{r.ivssd:02d} mm", 'AOD', f"{r.aod:02d} mm"),

        ('LVDD', f"{r.lvdd:02d} mm", 'LAD', f"{r.lad:02d} mm"),

        ('LVSD', f"{r.lvsd:02d} mm", 'RAD', f"{r.rad:02d} mm"),

        ('LVPWDD', f"{r.lvpwdd:02d} mm", 'RVD', f"{r.rvd:02d} mm"),

        ('LPWSD', f"{r.lpwsd:02d} mm", 'TAPSE', f"{r.tapse:02d} mm"),

    ]



    # Geometry and styles

    table_top = y

    row_h = 9.5 * mm

    n_rows = len(rows)

    table_h2 = row_h * n_rows

    table_w2 = right - left

    col_w = table_w2 / 4.0  # 4 equal columns

    col_positions = [left + i * col_w for i in range(5)]



    # Draw grid first

    p.saveState()

    p.setLineWidth(1.0)

    # Outer box

    p.rect(left, table_top - table_h2, table_w2, table_h2, stroke=1, fill=0)

    # Horizontal lines

    for i in range(1, n_rows):

        y_line = table_top - i * row_h

        p.line(left, y_line, right, y_line)

    # Vertical lines

    for i in range(1, 4):

        p.line(col_positions[i], table_top, col_positions[i], table_top - table_h2)

    # Content

    for i, (l1, v1, l2, v2) in enumerate(rows):

        ry = table_top - i * row_h

        baseline = ry - row_h + 3.0 * mm

        p.setFont('Times-Bold', 12)

        p.drawString(col_positions[0] + 2.2 * mm, baseline, l1)

        p.drawCentredString((col_positions[1] + col_positions[2]) / 2, baseline, v1)

        p.drawString(col_positions[2] + 2.2 * mm, baseline, l2)

        p.drawCentredString((col_positions[3] + col_positions[4]) / 2, baseline, v2)

    p.restoreState()



    # Add a blank vertical space before the Comment section (similar to one Enter in Word)

    spacer = 14  # roughly one text line height

    y = table_top - table_h2 - spacer



    # Step 6: Comment typography (bold label, wrapped paragraphs, consistent leading)

    p.setFont(FONT_BOLD, 13)

    p.drawString(left, y, 'Comment:')

    y -= 16



    def wrap_paragraph(text, font_name, font_size, max_width):

        words = text.split()

        lines, line = [], ''

        space_w = pdfmetrics.stringWidth(' ', font_name, font_size)

        cur_w = 0

        for w in words:

            ww = pdfmetrics.stringWidth(w, font_name, font_size)

            if line and cur_w + space_w + ww > max_width:

                lines.append(line)

                line = w

                cur_w = ww

            else:

                if line:

                    line += ' ' + w

                    cur_w += space_w + ww

                else:

                    line = w

                    cur_w = ww

        if line:

            lines.append(line)

        return lines or ['']



    p.setFont(FONT_REG, 15.5)

    leading = 17

    max_w = right - left

    comment_text = (r.comment or '').replace('Acritic valve', 'Aortic valve')

    for para in comment_text.split('\n'):

        paras = wrap_paragraph(para.strip(), FONT_REG, 15.5, max_w)

        for li in paras:

            p.drawString(left, y, li)

            y -= leading

        if para.strip():

            y -= 2  # small paragraph gap



    # Extra space between comment interpretation and conclusion title

    y -= 14



    # Step 6: Conclusion with highlighted text support (custom color + line selection)

    p.setFont(FONT_BOLD, 13)

    p.drawString(left, y, 'Conclusion:')

    y -= 16

    p.setFont(FONT_BOLDITALIC, 13.5)

    concl_leading = 19

    line_height = 15

    

    # Parse selected lines to highlight (1-based indices, e.g., "1,3")

    hl_lines_str = (getattr(r, 'conclusion_hl_lines', '') or '').strip()

    hl_lines = set()

    for tok in hl_lines_str.split(','):

        tok = tok.strip()

        if tok.isdigit():

            try:

                hl_lines.add(int(tok))

            except Exception:

                pass



    # Parse highlight color (hex -> RGB)

    def parse_hex_color(hex_str, default=(1.0, 1.0, 0.6)):

        s = (hex_str or '').strip()

        if s.startswith('#'):

            s = s[1:]

        if len(s) == 3:

            # Expand short form like FFF

            s = ''.join(ch*2 for ch in s)

        if len(s) != 6:

            return default

        try:

            r_ = int(s[0:2], 16) / 255.0

            g_ = int(s[2:4], 16) / 255.0

            b_ = int(s[4:6], 16) / 255.0

            return (r_, g_, b_)

        except Exception:

            return default



    hl_rgb = parse_hex_color(getattr(r, 'conclusion_hl_color', '#FFF59D'), default=(1.0, 1.0, 0.6))



    def draw_highlighted_text(text, x, y, max_width, color_rgb, whole_line=False):

        nonlocal p

        if not text:

            return y

            

        # Split text into segments: normal text and highlighted text

        segments = []

        remaining = text

        while True:

            start = remaining.find('<hl>')

            if start == -1:

                if remaining:

                    segments.append((False, remaining))

                break

            

            # Add text before highlight

            if start > 0:

                segments.append((False, remaining[:start]))

            

            # Find end of highlight

            end = remaining.find('</hl>', start)

            if end == -1:

                # No closing tag, treat as normal text

                segments.append((False, remaining[start:]))

                break

                

            # Add highlighted text

            segments.append((True, remaining[start+4:end]))

            remaining = remaining[end+5:]

        

        # Render the segments

        x_pos = x

        line_y = y

        current_line = []

        current_line_width = 0

        

        def draw_line(line_segments, y_pos):

            nonlocal x_pos

            x_pos = x

            # Optionally draw one background spanning the actual text width for this wrapped line

            if whole_line and line_segments:

                total_width = 0

                for _, seg in line_segments:

                    total_width += p.stringWidth(seg, FONT_BOLDITALIC, 13.5)

                pad = 1.5  # small horizontal padding for nicer look

                p.saveState()

                try:

                    p.setFillColorRGB(*color_rgb)

                except Exception:

                    p.setFillColor(colors.yellow)

                # Raise further into glyph area (higher and slightly thinner)

                p.rect(x - pad, y_pos - 5, total_width + 2*pad, 13, fill=1, stroke=0)

                p.restoreState()

            for is_hl, seg in line_segments:

                if is_hl:

                    # Calculate text width for highlighting

                    text_width = p.stringWidth(seg, FONT_BOLDITALIC, 13.5)

                    # Draw highlight background

                    p.saveState()

                    try:

                        p.setFillColorRGB(*color_rgb)

                    except Exception:

                        p.setFillColor(colors.yellow)

                    # Raise further into glyph area (higher and slightly thinner)

                    p.rect(x_pos, y_pos - 5, text_width, 13, fill=1, stroke=0)

                    p.restoreState()

                    # Draw text

                    p.setFillColor(colors.black)

                    p.drawString(x_pos, y_pos, seg)

                else:

                    p.drawString(x_pos, y_pos, seg)

                x_pos += p.stringWidth(seg, FONT_BOLDITALIC, 13.5)

        

        for is_hl, seg in segments:

            words = seg.split(' ')

            for word in words:

                word_width = p.stringWidth(word + ' ', FONT_BOLDITALIC, 13.5)

                if current_line and (x_pos + word_width) > (left + max_width):

                    # Draw current line and start new line

                    draw_line(current_line, line_y)

                    current_line = []

                    x_pos = x

                    line_y -= line_height

                

                current_line.append((is_hl, word + ' '))

                x_pos += word_width

        

        # Draw any remaining text

        if current_line:

            draw_line(current_line, line_y)

        

        return line_y - line_height  # Return new y position after drawing

    

    # Process each line of the conclusion

    conclusion_text = (r.conclusion or '').replace('Acritic valve', 'Aortic valve')

    for idx, line in enumerate(conclusion_text.split('\n'), start=1):

        if line.strip():

            y = draw_highlighted_text(line.strip(), left, y, right - left - 20, hl_rgb, whole_line=(idx in hl_lines))

        else:

            y -= line_height



    # No content-wide border; title box and patient box/table provide structure per sample



    # Bottom contact bar: red rule, left address badge, right phone badge

    rule_y = margin - 14

    # Doctor name anchored just above the bottom rule (not part of footer)

    p.setFont('Times-Bold', 11)

    doc_name = r.ref_doctor or 'Dr. Hussein M. Mohamed'

    if doc_name and not doc_name.lower().startswith('dr.'):

        doc_name = f'Dr. {doc_name}'

    # Raise signature line higher above the bottom rule

    p.drawString(left, rule_y + 46, doc_name)

    p.saveState()

    try:

        p.setStrokeColorRGB(0.85, 0.0, 0.0)

    except Exception:

        p.setStrokeColor(colors.red)

    p.setLineWidth(2.0)

    p.line(left, rule_y, right, rule_y)

    p.restoreState()



    # Badges (inside footer area, below the red rule)

    badge_h = 8 * mm

    pad_x = 4

    pad_y = 2

    # Left badge (address)

    addr_text = 'Dumbuluq - Total Area, Airport Road no. 1'

    p.setFont('Times-Bold', 11)

    text_w = pdfmetrics.stringWidth(addr_text, 'Times-Roman', 11)

    badge_w = text_w + 16

    # Place badges below the rule (footer area)

    badge_y = margin - 34

    p.saveState()

    try:

        p.setStrokeColorRGB(0.2, 0.4, 0.8)

    except Exception:

        pass

    p.roundRect(left, badge_y, badge_w, badge_h, 2.5 * mm, stroke=0, fill=0)

    # little blue dot icon

    try:

        p.setFillColorRGB(0.2, 0.4, 0.8)

    except Exception:

        pass

    p.setFillColor(colors.black)

    p.drawString(left + 10, badge_y + pad_y + 1, addr_text)

    p.restoreState()



    # Right badge (phone)

    phone_text = '+252 634064250'

    p.setFont('Times-Bold', 11)

    phone_w = pdfmetrics.stringWidth(phone_text, 'Times-Roman', 11) + 18

    phone_x = right - phone_w

    p.saveState()

    try:

        p.setStrokeColorRGB(0.0, 0.6, 0.0)

    except Exception:

        pass

    p.roundRect(phone_x, badge_y, phone_w, badge_h, 2.5 * mm, stroke=0, fill=0)

    try:

        p.setFillColorRGB(0.0, 0.6, 0.0)

    except Exception:

        pass

    p.setFillColor(colors.black)

    p.drawRightString(right - 4, badge_y + pad_y + 1, phone_text)



    p.showPage()

    p.save()

    return response





def backup_export(request):

    """

    Dumps the entire database to a JSON file, zips it, and returns it as a download.

    """

    # Create an in-memory byte stream for the zip file

    zip_buffer = io.BytesIO()



    # Dump data to a string

    out = io.StringIO()

    # Dump all apps; you can restrict to 'report' if desired, but 'all' is a safer full backup.

    # Excluding contenttypes and sessions is usually good practice to avoid bloat/conflicts.

    call_command('dumpdata', exclude=['contenttypes', 'sessions'], stdout=out)

    json_data = out.getvalue()



    # Create the zip file

    timestamp = datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')

    filename_json = f'backup_{timestamp}.json'

    filename_zip = f'clinic_backup_{timestamp}.zip'



    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:

        zip_file.writestr(filename_json, json_data)



    # Prepare response

    zip_buffer.seek(0)

    response = FileResponse(zip_buffer, as_attachment=True, filename=filename_zip)

    return response





def backup_import(request):

    """

    Accepts a zip file upload, extracts the JSON backup, and loads it into the database.

    """

    if request.method == 'POST' and request.FILES.get('backup_file'):

        backup_file = request.FILES['backup_file']

        

        if not zipfile.is_zipfile(backup_file):

            return render(request, 'report/backup_import.html', {

                'error': 'Uploaded file is not a valid zip file.'

            })



        try:

            with zipfile.ZipFile(backup_file, 'r') as zf:

                # Find the .json file inside

                json_files = [f for f in zf.namelist() if f.endswith('.json')]

                if not json_files:

                    return render(request, 'report/backup_import.html', {

                        'error': 'No JSON backup file found inside the zip archive.'

                    })

                

                # Assume the first JSON file is the backup

                json_filename = json_files[0]

                with zf.open(json_filename) as json_file:

                    json_data = json_file.read().decode('utf-8')

                    

                    # Fix app name if backup was created from different app name

                    json_data = json_data.replace('"report.patientreport"', '"demo.patientreport"')

                    json_data = json_data.replace('"report."', '"demo."')

                    

                    # Filter out auth.User and related user profile data to avoid conflicts
                    # Only keep PatientReport data
                    import json as json_lib
                    data = json_lib.loads(json_data)
                    filtered_data = [item for item in data if item.get('model') == 'demo.patientreport']
                    json_data = json_lib.dumps(filtered_data)

                    

                    # Save temporarily to disk because loaddata expects a file path or stdin, 

                    # but call_command with 'loaddata' and stdin is tricky. 

                    # Easier to use a named temporary file or just a temp file.

                    # Actually, loaddata can take a fixture label. 

                    # We can try to overwrite a temp file.

                    

                    temp_path = os.path.join(settings.BASE_DIR, 'temp_restore.json')

                    with open(temp_path, 'w', encoding='utf-8') as tf:

                        tf.write(json_data)

                    

                    try:

                        out = io.StringIO()

                        call_command('loaddata', temp_path, stdout=out)

                        msg = "Backup restored successfully."

                    except Exception as e:

                        msg = f"Error during loaddata: {str(e)}"

                        return render(request, 'report/backup_import.html', {'error': msg})

                    finally:

                        if os.path.exists(temp_path):

                            os.remove(temp_path)



            return render(request, 'report/backup_import.html', {'success': 'Backup restored successfully!'})



        except Exception as e:

             return render(request, 'report/backup_import.html', {'error': f"Error processing zip: {str(e)}"})



    return render(request, 'report/backup_import.html')


def delete_all_reports(request):
    """Delete all echocardiogram reports with confirmation"""
    if request.method == 'POST':
        try:
            # Get count before deletion
            count = PatientReport.objects.count()
            
            # Delete all reports
            PatientReport.objects.all().delete()
            
            messages.success(request, f'Successfully deleted {count} echocardiogram reports. You can now import new data.')
            return redirect('demo:report_list')
            
        except Exception as e:
            messages.error(request, f'Error deleting reports: {str(e)}')
            return redirect('demo:report_list')
    
    return render(request, 'report/delete_all_confirm.html', {
        'total_reports': PatientReport.objects.count()
    })
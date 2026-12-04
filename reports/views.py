"""Member 4: the community reports API.

GET  /api/reports?lat=&lon=&radius=   reports within the radius (default 100 km), newest first
POST /api/reports                     create a report
POST /api/reports/<id>/confirm        add one confirmation

The API uses no login or cookies, so there is nothing for a cross-site request to
steal and Django's CSRF check is switched off for it. Spam is limited instead by a
per-address rate limit, a 2 KB body limit and the checks in rules.py.
"""
import json

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST

from . import rules
from .models import CommunityReport

MAX_BODY_BYTES = 2048
post_limiter = rules.RateLimiter(limit=6, window_seconds=60)


def error(status, message):
    return JsonResponse({'error': message}, status=status)


def client_address(request):
    if settings.MAUSAM_TRUST_PROXY:
        forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '').split(',')[0].strip()
        if forwarded:
            return forwarded
    return request.META.get('REMOTE_ADDR') or 'unknown'


def active_reports():
    return CommunityReport.objects.filter(created_at__gt=timezone.now() - rules.REPORT_LIFETIME)


def prune():
    """Deletes expired reports and keeps only the newest MAX_STORED."""
    CommunityReport.objects.filter(created_at__lte=timezone.now() - rules.REPORT_LIFETIME).delete()
    extra = CommunityReport.objects.order_by('-created_at').values_list('pk', flat=True)[rules.MAX_STORED:]
    CommunityReport.objects.filter(pk__in=list(extra)).delete()


@csrf_exempt
@require_http_methods(['GET', 'POST'])
def reports(request):
    return create_report(request) if request.method == 'POST' else reports_near(request)


def reports_near(request):
    lat = rules.to_number(request.GET.get('lat'))
    lon = rules.to_number(request.GET.get('lon'))
    if lat is None or lon is None:
        return error(400, 'lat and lon are required')
    radius = rules.parse_radius(request.GET.get('radius'))

    found = []
    for report in active_reports().order_by('-created_at'):
        km = round(rules.distance_km(lat, lon, report.lat, report.lon))
        if km <= radius:
            found.append(report.to_dict(km=km))
    return JsonResponse({'reports': found})


def create_report(request):
    if not post_limiter.allow(client_address(request)):
        return error(429, 'Too many reports. Please wait a minute.')
    if len(request.body) > MAX_BODY_BYTES:
        return error(413, 'Request too large')
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return error(400, 'Invalid request')

    fields, problem = rules.validate_report(data)
    if problem:
        return error(400, problem)
    with transaction.atomic():
        report = CommunityReport.objects.create(**fields)
        prune()
    return JsonResponse({'report': report.to_dict()}, status=201)


@csrf_exempt
@require_POST
def confirm_report(request, report_id):
    if not post_limiter.allow(client_address(request)):
        return error(429, 'Too many requests. Please wait a minute.')
    # One UPDATE in the database, so two confirmations at once are both counted.
    updated = active_reports().filter(pk=report_id).update(confirms=F('confirms') + 1)
    if not updated:
        return error(404, 'Report not found')
    return JsonResponse({'report': CommunityReport.objects.get(pk=report_id).to_dict()})


def api_not_found(request, rest=''):
    return error(404, 'Not found')

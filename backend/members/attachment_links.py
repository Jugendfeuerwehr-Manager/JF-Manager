import hashlib
import io

from django.core import signing
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404
from django.urls import reverse
from PIL import Image, ImageOps
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from jf_manager_backend.private_media import private_file_response
from members.models import Attachment

SALT = "jf-attachment-preview-v1"
# Der Link selbst gewährt nichts: Anmeldung und Rechte am Besitzer werden bei jedem Abruf neu geprüft. Er muss aber so
# lange gelten, wie eine Seite (z. B. das Handout einer Übung) offen bleibt - fünf Minuten waren zu kurz (#67).
MAX_AGE_SECONDS = 12 * 60 * 60
# Bilder dürfen groß hochgeladen werden; im Browser wird eine verkleinerte Fassung gezeigt.
PREVIEW_WIDTHS = (400, 1600)
PREVIEW_DIR = "attachment_previews"


def preview_url(attachment, width=None):
    token = signing.dumps([attachment.pk, attachment.file.name], salt=SALT)
    url = reverse("attachment-preview", kwargs={"pk": attachment.pk, "token": token})
    return f"{url}?w={width}" if width else url


def _preview_name(attachment, width):
    digest = hashlib.sha1(attachment.file.name.encode()).hexdigest()[:16]  # neue Datei → neuer Cache-Eintrag
    return f"{PREVIEW_DIR}/{attachment.pk}-{digest}-{width}.jpg"


def scaled_preview(attachment, width):
    """Verkleinertes JPEG (EXIF-Drehung angewandt, ohne Metadaten); einmal erzeugt, dann aus dem Cache."""
    name = _preview_name(attachment, width)
    if not default_storage.exists(name):
        with attachment.file.open("rb") as source, Image.open(source) as image:
            image = ImageOps.exif_transpose(image).convert("RGB")
            image.thumbnail((width, width * 4))
            output = io.BytesIO()
            image.save(output, format="JPEG", quality=82, optimize=True)
        name = default_storage.save(name, ContentFile(output.getvalue()))
    return name


def delete_previews(attachment):
    if not attachment.file:
        return
    for width in PREVIEW_WIDTHS:
        name = _preview_name(attachment, width)
        if default_storage.exists(name):
            default_storage.delete(name)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def attachment_preview(request, pk, token):
    try:
        signed_id, file_name = signing.loads(token, salt=SALT, max_age=MAX_AGE_SECONDS)
        attachment = Attachment.objects.get(pk=pk)
        if signed_id != attachment.pk or not attachment.file or file_name != attachment.file.name:
            raise Http404
    except (signing.BadSignature, signing.SignatureExpired, Attachment.DoesNotExist, ValueError) as exc:
        raise Http404 from exc
    from members.api.viewsets.attachment_viewsets import AttachmentViewSet

    view = AttachmentViewSet()
    view.request = request
    view.action = "retrieve"
    view.kwargs = {"pk": pk}
    if not view.get_queryset().filter(pk=pk).exists():
        raise Http404
    width = request.query_params.get("w")
    if width and attachment.is_image():
        if not width.isdigit() or int(width) not in PREVIEW_WIDTHS:
            raise Http404
        try:
            name = scaled_preview(attachment, int(width))
        except (OSError, ValueError, Image.DecompressionBombError):
            return private_file_response(attachment.file, filename=attachment.name)
        response = FileResponse(default_storage.open(name, "rb"), content_type="image/jpeg")
        response["Cache-Control"] = "private, max-age=300"
        response["Vary"] = "Cookie, Authorization"
        response["Referrer-Policy"] = "no-referrer"
        response["Content-Security-Policy"] = "sandbox; default-src 'none'"
        response["X-Content-Type-Options"] = "nosniff"
        return response
    return private_file_response(attachment.file, filename=attachment.name)


def deny_direct_attachments(request):
    raise Http404

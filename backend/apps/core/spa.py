from pathlib import Path

from django.conf import settings
from django.http import FileResponse, HttpResponseNotFound


def spa_index(request):
    """Serve the React build's index.html (client-side routing). 404 when no build is bundled."""
    index = Path(getattr(settings, "FRONTEND_DIST", "")) / "index.html"
    if not index.is_file():
        return HttpResponseNotFound("Frontend build not found. Run `npm run build` in frontend/.")
    return FileResponse(open(index, "rb"), content_type="text/html")

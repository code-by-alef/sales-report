import secrets
from pathlib import Path
from threading import Lock
from typing import Annotated

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .powerpoint import render_powerpoint
from .sales import MAX_BYTES, Dataset, Issue, analyze, currency, integer, metrics, parse_csv, period_label, trend_label


HERE = Path(__file__).resolve().parent
EXAMPLE = HERE.parent / "examples" / "vendas.csv"
SAMPLE_ID = "exemplo"
MAX_UPLOADS = 8
PPTX_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
PAGE_HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}


def create_app() -> FastAPI:
    app = FastAPI(title="Relatório de Vendas", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    templates = Jinja2Templates(directory=HERE / "templates")
    templates.env.filters.update(currency=currency, integer=integer, period=period_label, trend_label=trend_label)
    sample, problems = parse_csv(EXAMPLE.read_bytes(), "Vendas de exemplo")
    if sample is None:
        raise ValueError(f"Invalid bundled CSV: {problems}")
    uploads: dict[str, Dataset] = {}
    lock = Lock()

    def page(request, status=200, **context):
        return templates.TemplateResponse(request, "index.html", context, status_code=status, headers=PAGE_HEADERS)

    def dataset_for(key):
        if key == SAMPLE_ID:
            return sample
        with lock:
            return uploads.get(key)

    def report_page(request, key, start, end, *, download=False, upload_issues=()):
        dataset = dataset_for(key)
        if dataset is None:
            return page(request, 404, error="Abra novamente o CSV ou use as vendas de exemplo.")
        start = dataset.start if start is None else start
        end = dataset.end if end is None else end
        context = dict(key=key, dataset=dataset, start=start, end=end, issues=upload_issues[:30],
                       issue_count=len(upload_issues))
        try:
            report = analyze(dataset, start, end)
        except ValueError:
            return page(request, 400, **context, error="Informe duas datas válidas, com a data inicial até a final.")
        if download:
            filename = f"vendas-{report.start}-a-{report.end}.pptx"
            return Response(render_powerpoint(report), media_type=PPTX_TYPE, headers={
                **PAGE_HEADERS, "Content-Disposition": f'attachment; filename="{filename}"',
            })
        return page(request, 400 if upload_issues else 200, **context, report=report, metrics=metrics(report))

    @app.get("/")
    def home(request: Request, dataset: str = SAMPLE_ID, start: str | None = None, end: str | None = None):
        return report_page(request, dataset, start, end)

    @app.get("/exportar")
    def export(request: Request, dataset: str = SAMPLE_ID, start: str | None = None, end: str | None = None):
        return report_page(request, dataset, start, end, download=True)

    @app.get("/exemplo.csv")
    def example():
        return FileResponse(EXAMPLE, filename="vendas-exemplo.csv", media_type="text/csv")

    @app.post("/carregar")
    def upload(
        request: Request, file: Annotated[UploadFile | None, File()] = None,
        dataset: str = SAMPLE_ID, start: str | None = None, end: str | None = None,
    ):
        if file is None or not file.filename:
            issues = [Issue(None, "arquivo", "Selecione um arquivo CSV.")]
            return report_page(request, dataset, start, end, upload_issues=issues)
        filename = file.filename.replace("\\", "/").rsplit("/", 1)[-1][:160]
        uploaded, issues = parse_csv(file.file.read(MAX_BYTES + 1), filename)
        if uploaded is None:
            return report_page(request, dataset, start, end, upload_issues=issues)
        key = secrets.token_urlsafe(24)
        with lock:
            if len(uploads) >= MAX_UPLOADS:
                uploads.pop(next(iter(uploads)))
            uploads[key] = uploaded
        return RedirectResponse(request.url_for("home").include_query_params(dataset=key), status_code=303)

    return app


app = create_app()

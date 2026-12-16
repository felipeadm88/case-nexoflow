from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.database import close_workspace_engines, init_db
from app.workspaces import (
    DEFAULT_WORKSPACE_ID,
    WORKSPACE_HEADER,
    WORKSPACE_QUERY_PARAM,
    current_workspace_id,
    get_workspace,
)
from app.processes.seed import seed_process_examples
from app.processes.services import ensure_schema
from app.processes.routes import (
    activities as process_activities,
    cycles as process_cycles,
    dashboard as process_dashboard,
    diagrams as process_diagrams,
    documentation as process_documentation,
    indicators as process_indicators,
    my_activities as process_my_activities,
    occurrences as process_occurrences,
    processes as process_registry,
    risks as process_risks,
)
from app.routes import conflicts, decisions, projects, sprints, tasks, workspaces
from app.strategy.routes import (
    context as strategy_context,
    dashboard as strategy_dashboard,
    indicators as strategy_indicators,
    initiatives as strategy_initiatives,
    objectives as strategy_objectives,
    plans as strategy_plans,
    swot as strategy_swot,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"


workspace_db_ready = {DEFAULT_WORKSPACE_ID}


@asynccontextmanager
async def lifespan(app: FastAPI):
    # O seed de demonstração roda apenas em banco completamente novo: assim a
    # limpeza de dados nunca é desfeita por um re-seed no startup.
    from app.database import DB_PATH

    fresh_database = not DB_PATH.exists()
    init_db()
    ensure_schema(DEFAULT_WORKSPACE_ID)

    if fresh_database:
        token = current_workspace_id.set(DEFAULT_WORKSPACE_ID)
        try:
            seed_process_examples()
        finally:
            current_workspace_id.reset(token)
    yield
    close_workspace_engines()
    workspace_db_ready.clear()
    workspace_db_ready.add(DEFAULT_WORKSPACE_ID)


app = FastAPI(title="Fluxo Ágil", lifespan=lifespan)


@app.middleware("http")
async def workspace_context(request, call_next):
    selected = request.headers.get(WORKSPACE_HEADER)
    if selected is None:
        selected = request.query_params.get(WORKSPACE_QUERY_PARAM)
    workspace_id = DEFAULT_WORKSPACE_ID if selected is None else selected.strip()

    if get_workspace(workspace_id) is None:
        return JSONResponse(
            status_code=400,
            content={"detail": f"Workspace inválido: {workspace_id}"},
        )

    if workspace_id not in workspace_db_ready:
        init_db(workspace_id)
        ensure_schema(workspace_id)
        workspace_db_ready.add(workspace_id)

    token = current_workspace_id.set(workspace_id)
    try:
        return await call_next(request)
    finally:
        current_workspace_id.reset(token)


app.include_router(workspaces.router)
app.include_router(projects.router)
app.include_router(tasks.router)
app.include_router(sprints.router)
app.include_router(decisions.router)
app.include_router(conflicts.router)

# Módulo de Gestão por Processos e Operações (aditivo, independente)
app.include_router(process_registry.router)
app.include_router(process_activities.router)
app.include_router(process_occurrences.router)
app.include_router(process_my_activities.router)
app.include_router(process_diagrams.router)
app.include_router(process_indicators.router)
app.include_router(process_cycles.router)
app.include_router(process_documentation.router)
app.include_router(process_risks.router)
app.include_router(process_dashboard.router)

# Módulo de Gestão Estratégica (aditivo, independente)
app.include_router(strategy_context.router)
app.include_router(strategy_swot.router)
app.include_router(strategy_objectives.router)
app.include_router(strategy_initiatives.router)
app.include_router(strategy_plans.router)
app.include_router(strategy_indicators.router)
app.include_router(strategy_dashboard.router)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/processos", include_in_schema=False)
def processos():
    return FileResponse(STATIC_DIR / "processos.html")


@app.get("/atividades", include_in_schema=False)
def atividades():
    return FileResponse(STATIC_DIR / "atividades.html")


@app.get("/estrategia", include_in_schema=False)
def estrategia():
    return FileResponse(STATIC_DIR / "estrategia.html")


@app.get("/indicadores", include_in_schema=False)
def indicadores():
    return FileResponse(STATIC_DIR / "indicadores.html")

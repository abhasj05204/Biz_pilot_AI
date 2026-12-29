import logging
from fastapi import FastAPI, Response, status, HTTPException, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from .config import get_settings
from .auth import router as auth_router, require_account_if_enabled
from .security import RequestBoundary
from .scenarios import ScenarioInput, ScenarioResult, compare_scenarios
from .intelligence import AnalysisInput, BusinessAnalysis
from .llm import CompatibleProvider, ProviderError
from .rag_service import load_index
from .studio import router as studio_router
from .calculators import router as calculator_router
from .guarded_routes import router as guarded_router
from .strategy_brief import router as strategy_brief_router
from .intent_routes import router as intent_router
from .grounded_analysis import GroundedResponse, analyze_with_retrieval
from .db import get_engine
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from .ideas import router as ideas_router
from .plan_routes import router as plan_router
from .saved_plans import router as saved_plan_router
from .conversation_routes import router as conversation_router
from .finance import FinancialInputs, Projection, project
from .strategy import StrategyInput, Candidate, recommend


class Health(BaseModel):
    status: str
    service: str = 'bizpilot-api'


def create_app() -> FastAPI:
    settings = get_settings()
    if settings.environment == 'production':
        raise RuntimeError('Production release blocked until authentication and record ownership are implemented')
    logging.getLogger('bizpilot').setLevel(settings.log_level)
    app = FastAPI(title='BizPilot AI', version='0.1.0', description='Business strategy platform foundation')

    app.add_middleware(RequestBoundary)

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError):
        logging.getLogger("bizpilot").warning("Database request failed: %s", type(exc).__name__)
        return JSONResponse(status_code=503, content={"detail":"Database temporarily unavailable. Reload before retrying a write."})


    @app.get('/health', response_model=Health, tags=['system'])
    def health() -> Health:
        return Health(status='ok')

    @app.get('/ready', response_model=Health, tags=['system'], responses={503: {'model': Health}})
    def ready(response: Response) -> Health:
        if not settings.database_url:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return Health(status='dependencies_not_verified')
        try:
            with get_engine().connect() as connection:
                connection.execute(text('SELECT 1 FROM business_ideas LIMIT 1'))
                connection.execute(text('SELECT 1 FROM analysis_runs LIMIT 1'))
                connection.execute(text('SELECT 1 FROM saved_plans LIMIT 1'))
                connection.execute(text('SELECT id, owner_id, title, version, state FROM conversation_projects LIMIT 1'))
                if settings.auth_required:
                    connection.execute(text('SELECT id FROM user_accounts LIMIT 1'))
                    connection.execute(text('SELECT token_hash FROM login_sessions LIMIT 1'))
                    connection.execute(text('SELECT owner_id FROM business_ideas LIMIT 1'))
                    connection.execute(text('SELECT owner_id FROM saved_plans LIMIT 1'))
        except SQLAlchemyError:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return Health(status='database_unavailable')
        return Health(status='ok')

    app.include_router(auth_router)
    app.include_router(studio_router, dependencies=[Depends(require_account_if_enabled)])
    app.include_router(calculator_router, dependencies=[Depends(require_account_if_enabled)])
    app.include_router(guarded_router, dependencies=[Depends(require_account_if_enabled)])
    app.include_router(strategy_brief_router, dependencies=[Depends(require_account_if_enabled)])
    app.include_router(intent_router, dependencies=[Depends(require_account_if_enabled)])
    app.include_router(ideas_router)
    app.include_router(plan_router, dependencies=[Depends(require_account_if_enabled)])
    app.include_router(saved_plan_router)
    app.include_router(conversation_router)

    @app.post('/api/v1/financials/project', response_model=Projection, tags=['financials'], dependencies=[Depends(require_account_if_enabled)])
    def financial_projection(payload: FinancialInputs) -> Projection:
        return project(payload)

    @app.post('/api/v1/strategies/recommend', response_model=list[Candidate], tags=['strategies'], dependencies=[Depends(require_account_if_enabled)])
    def strategy_recommendations(payload: StrategyInput):
        return recommend(payload)

    @app.post('/api/v1/financials/scenarios', response_model=list[ScenarioResult], tags=['financials'], dependencies=[Depends(require_account_if_enabled)])
    def scenarios(payload: ScenarioInput):
        return compare_scenarios(payload)

    @app.post('/api/v1/intelligence/analyze', response_model=BusinessAnalysis, tags=['intelligence'], dependencies=[Depends(require_account_if_enabled)])
    def analyze(payload: AnalysisInput):
        if not (settings.llm_base_url and settings.llm_model and settings.llm_api_key):
            raise HTTPException(503, 'AI provider not configured')
        try:
            provider = CompatibleProvider(settings.llm_base_url, settings.llm_api_key.get_secret_value(), settings.llm_model)
            return provider.analyze(payload)
        except (ProviderError, ValueError):
            raise HTTPException(503, 'AI provider unavailable') from None

    @app.post(
        '/api/v1/intelligence/grounded',
        response_model=GroundedResponse,
        tags=['intelligence'],
        dependencies=[Depends(require_account_if_enabled)],
        responses={429: {'description': 'LLM free-tier rate limit'}, 502: {'description': 'Invalid upstream generation'}, 503: {'description': 'RAG unavailable'}},
    )
    def grounded(payload: AnalysisInput):
        if not (settings.rag_manifest and settings.llm_base_url and settings.llm_model and settings.llm_api_key):
            raise HTTPException(503, 'RAG corpus or provider not configured')
        try:
            index = load_index(settings.rag_manifest, settings.rag_retrieval_mode, settings.rag_embedding_model_path, settings.rag_index_path)
            provider = CompatibleProvider(settings.llm_base_url, settings.llm_api_key.get_secret_value(), settings.llm_model)
            return analyze_with_retrieval(payload, index, provider)
        except ProviderError as exc:
            if exc.code == 'rate_limited':
                raise HTTPException(429, 'AI provider rate limit reached') from None
            if exc.code in ('invalid_structured_response', 'request_rejected', 'response_too_large'):
                raise HTTPException(502, 'AI provider rejected schema or returned invalid JSON; check backend logs for safe error category') from None
            if exc.code == 'authentication_failed':
                raise HTTPException(503, 'AI provider rejected credentials') from None
            raise HTTPException(503, 'AI provider temporarily unavailable') from None
        except ValueError:
            raise HTTPException(502, 'Retrieved context or citation references invalid') from None
        except (OSError, KeyError, TypeError, ImportError):
            raise HTTPException(503, 'RAG knowledge corpus unavailable') from None

    return app


app = create_app()

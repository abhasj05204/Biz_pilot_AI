import logging
from fastapi import FastAPI, Response, status
from pydantic import BaseModel
from .config import get_settings
from .ideas import router as ideas_router
from .finance import FinancialInputs, Projection, project
from .strategy import StrategyInput, Candidate, recommend


class Health(BaseModel):
    status: str
    service: str = 'bizpilot-api'


def create_app() -> FastAPI:
    settings = get_settings()
    logging.getLogger('bizpilot').setLevel(settings.log_level)
    app = FastAPI(title='BizPilot AI', version='0.1.0', description='Business strategy platform foundation')

    @app.get('/health', response_model=Health, tags=['system'])
    def health() -> Health:
        return Health(status='ok')

    @app.get('/ready', response_model=Health, tags=['system'], responses={503: {'model': Health}})
    def ready(response: Response) -> Health:
        # Readiness must not claim database connectivity before integration.
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return Health(status='dependencies_not_verified')

    app.include_router(ideas_router)

    @app.post('/api/v1/financials/project', response_model=Projection, tags=['financials'])
    def financial_projection(payload: FinancialInputs) -> Projection:
        return project(payload)

    @app.post('/api/v1/strategies/recommend', response_model=list[Candidate], tags=['strategies'])
    def strategy_recommendations(payload: StrategyInput):
        return recommend(payload)

    return app


app = create_app()

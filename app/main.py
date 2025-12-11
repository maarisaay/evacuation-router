import uvicorn
from fastapi import FastAPI
import logging
from app.api import router as evac_router
from app.core.routing_algo import RoutingService
from app.api import set_router_service

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("uvicorn")


def create_app():
    app = FastAPI(
        title="Evacuation Router API",
        description="Module generating optimized evacuation routes avoiding flood zones",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc"
    )

    # include  main API router
    app.include_router(evac_router, prefix="/api")

    # FastAPI startup event to pre-load the graph and initialize the service
    @app.on_event("startup")
    async def startup_event():
        logger.info("Application startup: Pre-loading data and initializing services...")
        try:
            # this will trigger GraphLoader and process GeoJSON files
            router_service = RoutingService()
            set_router_service(router_service)
            logger.info("Routing service initialized successfully")
        except RuntimeError as e:
            logger.critical(f"FATAL ERROR during startup: {e}")

    return app

app = create_app()

if __name__ == '__main__':
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)



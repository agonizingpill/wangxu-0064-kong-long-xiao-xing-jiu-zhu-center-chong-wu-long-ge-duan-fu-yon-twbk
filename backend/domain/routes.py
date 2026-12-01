"""Mount cage rail inventory, bench conversion and measured divider batch release."""
from fastapi import APIRouter

from domain import conversion_routes, reuse_routes, stock_routes

router = APIRouter()
router.include_router(stock_routes.router)
router.include_router(conversion_routes.router)
router.include_router(reuse_routes.router)

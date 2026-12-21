from fastapi import APIRouter

from . import auth, catalog, clients, operations, public

router = APIRouter()
router.include_router(auth.router)
router.include_router(public.router)
router.include_router(operations.router)
router.include_router(clients.router)
router.include_router(catalog.router)

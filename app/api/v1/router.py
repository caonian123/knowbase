from fastapi import APIRouter

from app.api.v1.endpoints import auth, users, logs, remote, workflow, department, contact

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(logs.router, prefix="/logs", tags=["logs"])
api_router.include_router(remote.router, prefix="/remote", tags=["remote"])
api_router.include_router(workflow.router, prefix="/workflow", tags=["workflow"])
api_router.include_router(department.router, prefix="/department", tags=["department"])
api_router.include_router(contact.router, prefix="/contact", tags=["contact"])

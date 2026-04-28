from fastapi import APIRouter

from app.api.v1.endpoints import auth, users, logs, remote, workflow, department, contact, captcha, models, conversation, chat, file

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(logs.router, prefix="/logs", tags=["logs"])
api_router.include_router(remote.router, prefix="/remote", tags=["remote"])
api_router.include_router(workflow.router, prefix="/workflow", tags=["workflow"])
api_router.include_router(department.router, prefix="/department", tags=["department"])
api_router.include_router(contact.router, prefix="/contact", tags=["contact"])
api_router.include_router(captcha.router, prefix="/captcha", tags=["captcha"])
api_router.include_router(models.router, prefix="/models", tags=["models"])
api_router.include_router(conversation.router, prefix="/conversation", tags=["conversation"])
api_router.include_router(chat.router, prefix="/chat", tags=["chat"])
api_router.include_router(file.router, prefix="/file", tags=["file"])

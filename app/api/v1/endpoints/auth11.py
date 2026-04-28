# from fastapi import APIRouter, Depends, HTTPException, status
# from fastapi.security import OAuth2PasswordRequestForm
# from sqlalchemy.ext.asyncio import AsyncSession

# from app.core.database import get_db
# from app.core.security import create_access_token
# from app.schemas.user import Token, UserCreate, UserResponse
# from app.services.user_service import UserService
# from app.repositories.user_repository import UserRepository

# router = APIRouter()


# @router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
# async def register(
#     user_in: UserCreate,
#     db: AsyncSession = Depends(get_db)
# ):
#     """用户注册"""
#     user_repo = UserRepository(db)
#     user_service = UserService(user_repo)
#     return await user_service.create_user(user_in)


# @router.post("/login", response_model=Token)
# async def login(
#     form_data: OAuth2PasswordRequestForm = Depends(),
#     db: AsyncSession = Depends(get_db)
# ):
#     """用户登录"""
#     user_repo = UserRepository(db)
#     user_service = UserService(user_repo)
    
#     user = await user_service.authenticate(form_data.username, form_data.password)
#     if not user:
#         raise HTTPException(
#             status_code=status.HTTP_401_UNAUTHORIZED,
#             detail="Incorrect username or password"
#         )
    
#     access_token = create_access_token(data={"sub": str(user.id)})
#     return {"access_token": access_token, "token_type": "bearer"}

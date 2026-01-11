"""
Authentication endpoints using Firestore.
"""

from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from loguru import logger

from backend.core.config import settings
from backend.core.firestore_db import get_firestore_client
from backend.models.firestore_user import (
    FirestoreUser, UserCreate, UserResponse, LoginRequest, Token
)

router = APIRouter()

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# OAuth2 scheme
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/token")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Hash a password."""
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Create a JWT access token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.access_token_expire_minutes)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.secret_key, algorithm="HS256")
    return encoded_jwt


async def get_current_user(token: str = Depends(oauth2_scheme)) -> UserResponse:
    """Get the current authenticated user."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        logger.info(f"=== JWT TOKEN VALIDATION ===")
        logger.info(f"Token received: {token[:20]}..." if token else "No token")
        
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        user_id: str = payload.get("sub")
        logger.info(f"JWT payload decoded successfully, user_id: {user_id}")
        
        if user_id is None:
            logger.error("No user_id found in JWT payload")
            raise credentials_exception
    except JWTError as e:
        logger.error(f"JWT decode error: {str(e)}")
        raise credentials_exception
    
    # Get user from Firestore
    db = get_firestore_client()
    user_ops = FirestoreUser(db)
    user_data = await user_ops.get_user_by_id(user_id)
    
    logger.info(f"Firestore user lookup result: {user_data is not None}")
    if user_data:
        logger.info(f"User found: {user_data.get('username', 'unknown')}")
    
    if user_data is None:
        logger.error(f"User not found in Firestore for user_id: {user_id}")
        raise credentials_exception
    
    logger.info(f"=== JWT VALIDATION SUCCESS ===")
    return UserResponse.from_firestore(user_data["id"], user_data)


async def get_current_active_user(current_user: UserResponse = Depends(get_current_user)) -> UserResponse:
    """Get the current active user."""
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user


@router.post("/register", response_model=UserResponse)
async def register_user(user_data: UserCreate):
    """Register a new user."""
    db = get_firestore_client()
    user_ops = FirestoreUser(db)
    
    # Check if username already exists
    existing_user = await user_ops.get_user_by_username(user_data.username)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered"
        )
    
    # Check if email already exists (if provided)
    if user_data.email:
        existing_email = await user_ops.get_user_by_email(user_data.email)
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )
    
    # Create new user
    hashed_password = get_password_hash(user_data.password)
    user_id = await user_ops.create_user(user_data, hashed_password)
    
    # Get the created user
    created_user = await user_ops.get_user_by_id(user_id)
    return UserResponse.from_firestore(created_user["id"], created_user)


@router.post("/login", response_model=Token)
async def login(login_data: LoginRequest):
    """Login with username and password."""
    db = get_firestore_client()
    user_ops = FirestoreUser(db)
    
    # Get user by username
    user_data = await user_ops.get_user_by_username(login_data.username)
    if not user_data or not verify_password(login_data.password, user_data["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Check if user is active
    if not user_data.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user"
        )
    
    # Update last login timestamp
    try:
        import pytz
        await user_ops.update_last_login(user_data["id"])
        logger.info(f"Updated last_login for user: {user_data['username']}")
    except Exception as e:
        logger.warning(f"Failed to update last_login: {str(e)}")
    
    # Create access token
    access_token_expires = timedelta(minutes=settings.access_token_expire_minutes)
    access_token = create_access_token(
        data={"sub": user_data["id"]}, expires_delta=access_token_expires
    )
    
    user_response = UserResponse.from_firestore(user_data["id"], user_data)
    
    return Token(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.access_token_expire_minutes * 60,
        user=user_response
    )


@router.post("/token", response_model=Token)
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends()):
    """OAuth2 compatible token login."""
    db = get_firestore_client()
    user_ops = FirestoreUser(db)
    
    # Get user by username
    user_data = await user_ops.get_user_by_username(form_data.username)
    if not user_data or not verify_password(form_data.password, user_data["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Check if user is active
    if not user_data.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user"
        )
    
    # Update last login timestamp
    try:
        await user_ops.update_last_login(user_data["id"])
        logger.info(f"Updated last_login for user: {user_data['username']}")
    except Exception as e:
        logger.warning(f"Failed to update last_login: {str(e)}")
    
    # Create access token
    access_token_expires = timedelta(minutes=settings.access_token_expire_minutes)
    access_token = create_access_token(
        data={"sub": user_data["id"]}, expires_delta=access_token_expires
    )
    
    user_response = UserResponse.from_firestore(user_data["id"], user_data)
    
    return Token(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.access_token_expire_minutes * 60,
        user=user_response
    )


@router.get("/me", response_model=UserResponse)
async def read_users_me(current_user: UserResponse = Depends(get_current_active_user)):
    """Get current user information."""
    return current_user


@router.get("/verify-token")
async def verify_token(current_user: UserResponse = Depends(get_current_active_user)):
    """Verify the current token."""
    return {"valid": True, "user_id": current_user.id}


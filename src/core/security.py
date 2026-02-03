from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
import secrets

security = HTTPBasic()


def validate_credentials(request: Request, credentials: HTTPBasicCredentials = Depends(security)) -> str:
    """
    Validates HTTP Basic Authentication credentials against stored application
    credentials using constant-time comparison to prevent timing attacks.

    :param request: FastAPI Request object to access app state
    :param credentials: HTTP Basic Authentication credentials containing username
        and password
    :type credentials: HTTPBasicCredentials
    :return: The validated username if authentication succeeds
    :rtype: str
    :raises HTTPException: When username or password is incorrect (401
        Unauthorized status)
    """
    correct_username = secrets.compare_digest(
        request.app.state.credentials.get("username"), credentials.username
    )
    correct_password = secrets.compare_digest(
        request.app.state.credentials.get("password"), credentials.password
    )

    if not (correct_username and correct_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username

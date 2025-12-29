"""
Autenticação e Autorização

Middleware e dependências para autenticação JWT com NextAuth.
"""
import os
import logging
from typing import Optional
from fastapi import HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from pydantic import BaseModel

logger = logging.getLogger(__name__)

# Security scheme para Bearer token
# auto_error=False permite que o erro seja tratado manualmente
security = HTTPBearer(auto_error=False)


class TokenData(BaseModel):
    """Dados extraídos do token JWT."""
    sub: str
    email: Optional[str] = None
    name: Optional[str] = None
    organizationId: Optional[str] = None
    projectId: Optional[str] = None
    roleOrg: Optional[str] = None
    roleProj: Optional[str] = None


def get_jwt_secret() -> str:
    """Obtém o secret do JWT das variáveis de ambiente."""
    secret = os.getenv("NEXTAUTH_SECRET")
    if not secret:
        raise ValueError("NEXTAUTH_SECRET não configurado no backend")
    return secret


async def verify_token(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)
) -> TokenData:
    """
    Verifica e decodifica o token JWT.
    
    Args:
        credentials: Credenciais HTTP com Bearer token
        
    Returns:
        TokenData: Dados do token decodificado
        
    Raises:
        HTTPException: Se o token for inválido ou expirado
    """
    if not credentials:
        logger.warning("❌ Requisição sem token de autenticação (header Authorization não encontrado)")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de autenticação não fornecido. Por favor, faça login novamente.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    token = credentials.credentials
    
    if not token:
        logger.warning("❌ Token vazio fornecido")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de autenticação inválido (vazio).",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    secret = get_jwt_secret()
    
    try:
        logger.debug(f"🔍 Verificando token (primeiros 20 chars): {token[:20]}...")
        # Decodificar token
        payload = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            options={"verify_signature": True, "verify_exp": True}
        )
        
        # Extrair dados do token
        token_data = TokenData(
            sub=payload.get("sub"),
            email=payload.get("email"),
            name=payload.get("name"),
            organizationId=payload.get("organizationId"),
            projectId=payload.get("projectId"),
            roleOrg=payload.get("roleOrg"),
            roleProj=payload.get("roleProj"),
        )
        
        if not token_data.sub:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token inválido: sub não encontrado"
            )
        
        logger.debug(f"✅ Token válido para usuário: {token_data.sub}")
        return token_data
        
    except JWTError as e:
        logger.warning(f"❌ Token inválido: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Token inválido: {str(e)}"
        )
    except Exception as e:
        logger.error(f"❌ Erro ao verificar token: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro ao processar autenticação"
        )


# Dependency opcional (para endpoints que podem funcionar com ou sem auth)
async def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(
        HTTPBearer(auto_error=False)
    )
) -> Optional[TokenData]:
    """
    Obtém o usuário atual se autenticado, caso contrário retorna None.
    
    Útil para endpoints que funcionam com ou sem autenticação.
    """
    if not credentials:
        return None
    
    try:
        return await verify_token(credentials)
    except HTTPException:
        return None


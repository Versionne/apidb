"""
Prompt Loader Utility

Carrega e formata prompts a partir de arquivos de template.
Padrão: Utility / Helper
"""
import os
from pathlib import Path
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class PromptLoader:
    """
    Utilitário para carregar e formatar prompts.
    
    Responsabilidades:
    - Carregar templates de prompts de arquivos
    - Formatar templates com variáveis
    - Cache de prompts carregados
    """
    
    def __init__(self, prompts_dir: Optional[Path] = None):
        """
        Inicializa o loader.
        
        Args:
            prompts_dir: Diretório onde os prompts estão armazenados
                        Se None, usa o diretório padrão dos use cases
        """
        if prompts_dir is None:
            # Diretório padrão: app/use_cases/transform_openapi/prompts/
            base_dir = Path(__file__).parent.parent
            self.prompts_dir = base_dir / "use_cases" / "transform_openapi" / "prompts"
        else:
            self.prompts_dir = prompts_dir
        
        self._cache: Dict[str, str] = {}
        logger.debug(f"PromptLoader initialized with dir: {self.prompts_dir}")
    
    def load(self, prompt_name: str) -> str:
        """
        Carrega um prompt do arquivo.
        
        Args:
            prompt_name: Nome do arquivo de prompt (sem extensão)
            
        Returns:
            str: Conteúdo do prompt
            
        Raises:
            FileNotFoundError: Se o arquivo não existir
        """
        # Verifica cache
        if prompt_name in self._cache:
            return self._cache[prompt_name]
        
        # Carrega do arquivo
        prompt_file = self.prompts_dir / f"{prompt_name}.md"
        
        if not prompt_file.exists():
            raise FileNotFoundError(f"Prompt file not found: {prompt_file}")
        
        with open(prompt_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Armazena em cache
        self._cache[prompt_name] = content
        logger.debug(f"Loaded prompt: {prompt_name}")
        
        return content
    
    def format(self, prompt_name: str, **kwargs) -> str:
        """
        Carrega e formata um prompt com variáveis.
        
        Args:
            prompt_name: Nome do arquivo de prompt
            **kwargs: Variáveis para formatar o template
            
        Returns:
            str: Prompt formatado
            
        Example:
            prompt = loader.format("analyze_endpoint", 
                                  method="GET", 
                                  path="/users", 
                                  spec="{...}")
        """
        template = self.load(prompt_name)
        
        try:
            formatted = template.format(**kwargs)
            return formatted
        except KeyError as e:
            raise ValueError(f"Missing variable in prompt template {prompt_name}: {e}")
    
    def clear_cache(self):
        """Limpa o cache de prompts carregados."""
        self._cache.clear()
        logger.debug("Prompt cache cleared")


# Instância global singleton
_default_loader: Optional[PromptLoader] = None


def get_prompt_loader() -> PromptLoader:
    """
    Retorna instância singleton do PromptLoader.
    
    Returns:
        PromptLoader: Instância compartilhada
    """
    global _default_loader
    
    if _default_loader is None:
        _default_loader = PromptLoader()
    
    return _default_loader


def load_prompt(prompt_name: str) -> str:
    """
    Função de conveniência para carregar prompt.
    
    Args:
        prompt_name: Nome do prompt
        
    Returns:
        str: Conteúdo do prompt
    """
    return get_prompt_loader().load(prompt_name)


def format_prompt(prompt_name: str, **kwargs) -> str:
    """
    Função de conveniência para formatar prompt.
    
    Args:
        prompt_name: Nome do prompt
        **kwargs: Variáveis para formatar
        
    Returns:
        str: Prompt formatado
    """
    return get_prompt_loader().format(prompt_name, **kwargs)


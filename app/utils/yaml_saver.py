"""
Utility: YAML Saver

Utilitário para salvar YAMLs gerados em disco.
"""
import os
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)


class YAMLSaver:
    """
    Gerencia salvamento de YAMLs gerados.
    
    Singleton pattern para garantir consistência
    no diretório de saída.
    """
    
    _instance: Optional["YAMLSaver"] = None
    
    def __new__(cls, output_dir: str = "yaml/"):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self, output_dir: str = "yaml/"):
        if self._initialized:
            return
        
        self.output_dir = Path(output_dir)
        self._initialized = True
    
    def save(
        self,
        integration_name: str,
        yaml_content: str,
        add_timestamp: bool = False
    ) -> Optional[str]:
        """
        Salva YAML em disco.
        
        Args:
            integration_name: Nome da integração (usado como nome do arquivo)
            yaml_content: Conteúdo YAML a ser salvo
            add_timestamp: Se True, adiciona timestamp ao nome do arquivo
            
        Returns:
            Path do arquivo salvo ou None em caso de erro
        """
        try:
            # Cria diretório se não existir
            self.output_dir.mkdir(parents=True, exist_ok=True)
            
            # Gera nome do arquivo
            filename = self._generate_filename(integration_name, add_timestamp)
            filepath = self.output_dir / filename
            
            # Salva arquivo
            filepath.write_text(yaml_content, encoding='utf-8')
            
            logger.info(f"✅ YAML salvo: {filepath}")
            return str(filepath)
            
        except Exception as e:
            logger.error(f"❌ Erro ao salvar YAML: {e}")
            return None
    
    def _generate_filename(self, integration_name: str, add_timestamp: bool) -> str:
        """Gera nome do arquivo com ou sem timestamp."""
        # Sanitiza o nome da integração
        safe_name = integration_name.replace(" ", "_").replace("/", "_").lower()
        
        if add_timestamp:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            return f"{safe_name}_{timestamp}.yaml"
        
        return f"{safe_name}.yaml"
    
    def get_saved_files(self) -> list[str]:
        """Retorna lista de arquivos YAML salvos."""
        if not self.output_dir.exists():
            return []
        
        return [
            str(f) for f in self.output_dir.glob("*.yaml")
        ]
    
    def clear_directory(self):
        """Remove todos os YAMLs do diretório."""
        if not self.output_dir.exists():
            return
        
        for file in self.output_dir.glob("*.yaml"):
            file.unlink()
        
        logger.info(f"🗑️  Diretório {self.output_dir} limpo")


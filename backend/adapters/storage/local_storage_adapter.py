import os
from typing import BinaryIO, Union
from backend.adapters.storage.base import BaseStorageAdapter

class LocalStorageAdapter(BaseStorageAdapter):
    """Local filesystem storage adapter with strict canonical path traversal protection."""

    def __init__(self, base_upload_dir: str):
        self.base_dir = os.path.realpath(base_upload_dir)
        os.makedirs(self.base_dir, exist_ok=True)

    def _get_safe_path(self, relative_path: str) -> str:
        """Resolve path and verify that it strictly resides within base_dir."""
        # Normalize separators
        clean_rel = relative_path.replace('\\', '/').lstrip('/')
        resolved = os.path.realpath(os.path.join(self.base_dir, clean_rel))
        
        # Security assertion: realpath must start with base_dir + separator (or equal base_dir)
        if not (resolved == self.base_dir or resolved.startswith(self.base_dir + os.sep)):
            raise PermissionError(f"Security violation: Path traversal detected for path '{relative_path}'.")
        return resolved

    def save_file(self, file_content: Union[bytes, BinaryIO], relative_destination: str) -> str:
        target_path = self._get_safe_path(relative_destination)
        os.makedirs(os.path.dirname(target_path), exist_ok=True)

        if isinstance(file_content, bytes):
            with open(target_path, 'wb') as f:
                f.write(file_content)
        else:
            with open(target_path, 'wb') as f:
                f.write(file_content.read())

        # Return standardized relative path
        return os.path.relpath(target_path, self.base_dir).replace('\\', '/')

    def retrieve_file(self, relative_path: str) -> bytes:
        target_path = self._get_safe_path(relative_path)
        if not os.path.isfile(target_path):
            raise FileNotFoundError(f"File not found in storage: {relative_path}")
        with open(target_path, 'rb') as f:
            return f.read()

    def delete_file(self, relative_path: str) -> bool:
        target_path = self._get_safe_path(relative_path)
        if os.path.isfile(target_path):
            os.remove(target_path)
            return True
        return False

    def file_exists(self, relative_path: str) -> bool:
        try:
            target_path = self._get_safe_path(relative_path)
            return os.path.isfile(target_path)
        except PermissionError:
            return False

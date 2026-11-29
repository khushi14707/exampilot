from abc import ABC, abstractmethod
from typing import BinaryIO, Union

class BaseStorageAdapter(ABC):
    """Abstract interface defining the physical file storage port for ExamPilot."""

    @abstractmethod
    def save_file(self, file_content: Union[bytes, BinaryIO], relative_destination: str) -> str:
        """Persist file and return its normalized relative storage path."""
        pass

    @abstractmethod
    def retrieve_file(self, relative_path: str) -> bytes:
        """Retrieve stored file binary content."""
        pass

    @abstractmethod
    def delete_file(self, relative_path: str) -> bool:
        """Delete stored file from storage."""
        pass

    @abstractmethod
    def file_exists(self, relative_path: str) -> bool:
        """Check whether a file exists in storage."""
        pass

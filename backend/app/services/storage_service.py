"""
Persistent file storage service for ConceptLens AI.
Uses Vercel Blob when BLOB_READ_WRITE_TOKEN is configured, and falls back
to the local UPLOAD_DIR filesystem for local development.
"""
import logging
import os
from typing import Optional

from app.core.config import settings

logger = logging.getLogger("conceptlens.storage")


class StorageService:
    """Manages persistent storage of student-uploaded learning evidence."""

    def _ensure_blob_env(self) -> None:
        token = settings.BLOB_READ_WRITE_TOKEN.strip()
        if token and not os.environ.get("BLOB_READ_WRITE_TOKEN"):
            os.environ["BLOB_READ_WRITE_TOKEN"] = token

    def _safe_local_path(self, stored_filename: str) -> str:
        base_dir = os.path.realpath(settings.UPLOAD_DIR)
        os.makedirs(base_dir, exist_ok=True)
        candidate = os.path.realpath(os.path.join(base_dir, stored_filename))
        if not (candidate == base_dir or candidate.startswith(base_dir + os.sep)):
            raise ValueError("Invalid storage filename path.")
        return candidate

    def save_file(
        self,
        stored_filename: str,
        file_bytes: bytes,
        student_id: str,
        content_type: Optional[str] = None,
    ) -> Optional[str]:
        """
        Persist uploaded bytes. Returns a remote blob URL when stored in
        Vercel Blob, or None when stored locally in UPLOAD_DIR.
        """
        if settings.is_blob_configured:
            from vercel.blob import sync as blob_sync

            self._ensure_blob_env()
            pathname = f"uploads/{student_id}/{stored_filename}"
            access = "public" if settings.BLOB_ACCESS.strip().lower() == "public" else "private"
            result = blob_sync.put_blob(
                pathname,
                file_bytes,
                access=access,
                content_type=content_type or "application/octet-stream",
                allow_overwrite=True,
            )
            return result.url

        local_path = self._safe_local_path(stored_filename)
        with open(local_path, "wb") as f_out:
            f_out.write(file_bytes)
        return None

    def read_file(self, stored_filename: str, storage_url: Optional[str] = None) -> bytes:
        """Read uploaded bytes from Vercel Blob (if storage_url is set) or local disk."""
        if storage_url:
            if not settings.is_blob_configured:
                raise FileNotFoundError("Remote blob storage is not configured.")
            from vercel.blob import sync as blob_sync

            self._ensure_blob_env()
            access = "public" if settings.BLOB_ACCESS.strip().lower() == "public" else "private"
            result = blob_sync.get_blob(
                storage_url,
                access=access,
            )
            return result.body

        local_path = self._safe_local_path(stored_filename)
        if not os.path.isfile(local_path):
            raise FileNotFoundError("Uploaded file not found.")
        with open(local_path, "rb") as f_in:
            return f_in.read()

    def delete_file(self, stored_filename: str, storage_url: Optional[str] = None) -> None:
        """Best-effort deletion from Vercel Blob and/or local disk."""
        if storage_url and settings.is_blob_configured:
            try:
                from vercel.blob import sync as blob_sync

                self._ensure_blob_env()
                blob_sync.delete_blob(storage_url)
            except Exception as exc:
                logger.warning("Failed to delete remote blob %s: %s", storage_url, exc)

        try:
            local_path = self._safe_local_path(stored_filename)
            if os.path.isfile(local_path):
                os.remove(local_path)
        except Exception as exc:
            logger.warning("Failed to delete local file %s: %s", stored_filename, exc)


storage_service = StorageService()

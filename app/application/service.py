"""Application facade used by the desktop controller."""
from app.application.scanner import scan
from app.application.trash import move_to_trash
from app.application.organizer import plan_moves, apply_moves
from app.infrastructure.repository import CatalogRepository
from app.infrastructure.dependency_setup import missing_dependencies, install_dependencies


class CatalogService:
    def __init__(self, database, repository=None):
        self.database = database
        self.repository = repository if repository is not None else CatalogRepository(database)

    def scan_drive(self, label, root, progress, replace=False):
        return scan(self.database, label, root, progress, replace)

    def preview_organization(self, label):
        return plan_moves(self.database, label)

    def organize_drive(self, label, root, moves, progress):
        return apply_moves(self.database, label, root, moves, progress)

    def missing_media_tools(self):
        return missing_dependencies()

    def install_media_tools(self, progress):
        return install_dependencies(progress)

    def update_metadata(self, label, relative, updates):
        return self.repository.update_metadata(label, relative, updates)

    def trash_file(self, label, relative):
        return move_to_trash(self.database, label, relative)

"""Application facade used by the desktop controller."""
from app.application.scanner import scan
from app.infrastructure import online_metadata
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

    def update_metadata_batch(self, entries, updates):
        return self.repository.update_metadata_batch(entries, updates)

    def trash_file(self, label, relative):
        return move_to_trash(self.database, label, relative)

    def search_metadata(self, provider, query, category, year='', token='', *, storefront='US'):
        return online_metadata.search(provider, query, category, year, token, storefront=storefront)

    def fetch_metadata(self, match, category, season='', episode='', token=''):
        return online_metadata.details(match, category, season, episode, token)

    def save_online_metadata(self, label, relative, fields, artwork=None):
        return self.repository.update_metadata(label, relative, fields, artwork=artwork, online=True)

    def preview_show_episode_metadata(self, key, match):
        from app.domain.show_episode_metadata import plan_updates
        from app.infrastructure.show_episode_catalog import show_catalog_members
        from app.infrastructure.show_episode_provider import fetch_tvmaze_episodes

        episodes = fetch_tvmaze_episodes(match)
        members = show_catalog_members(self.database, key)
        if not members:
            raise ValueError("This show is no longer in the catalog.")
        return plan_updates(key, match.title, members, episodes)

    def save_show_episode_metadata(self, plan):
        from app.infrastructure.show_episode_catalog import save_show_episode_plan

        return save_show_episode_plan(self.database, plan)

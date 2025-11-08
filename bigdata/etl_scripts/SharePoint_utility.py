import os
from pathlib import Path

from typing import Optional

from dotenv import load_dotenv

from office365.runtime.client_request_exception import ClientRequestException
from office365.runtime.auth.client_credential import ClientCredential
from office365.sharepoint.client_context import ClientContext
from office365.sharepoint.files.collection import FileCollection
from office365.sharepoint.files.file import File
from office365.sharepoint.folders.folder import Folder

import urllib.parse

dotenv_path = os.path.join(os.path.dirname(__file__), ".env")
load_dotenv(dotenv_path)


def get_sharepoint_context_using_app() -> ClientContext:
    SP_site_url = os.environ.get("SHAREPOINT_SITE_URL")
    SP_client_id = os.environ.get("SHAREPOINT_CLIENT_ID")
    # SP_client_secret = urllib.parse.quote(os.environ.get("SHAREPOINT_CLIENT_SECRET"), safe='')
    SP_client_secret = os.environ.get("SHAREPOINT_CLIENT_SECRET")

    client_credentials = ClientCredential(SP_client_id, SP_client_secret)

    ctx = ClientContext(SP_site_url).with_credentials(client_credentials)

    return ctx


def SharePoint__get_folder_obj(target_folder_url: str) -> Folder:
    ctx = get_sharepoint_context_using_app()

    return (
        ctx.web.get_folder_by_server_relative_path(target_folder_url)
        .get()
        .execute_query()
    )


def SharePoint__list_folders():
    ctx = get_sharepoint_context_using_app()

    def enum_folder(parent_folder: Folder, action):
        """
        :type parent_folder: Folder
        :type action: (Folder)-> None
        """
        parent_folder.expand(["Folders"]).get().execute_query_retry()
        action(parent_folder)
        for folder in parent_folder.folders:
            enum_folder(folder, action)

    def print_folder_stat(folder):
        """
        :type folder: Folder
        """
        print(folder.serverRelativeUrl)
        print(folder.time_created)

    root_folder = ctx.web.default_document_library().root_folder
    enum_folder(root_folder, print_folder_stat)


def SharePoint__list_files_in_folder(target_folder_url: str, recursive: bool=False) -> FileCollection:
    ctx = get_sharepoint_context_using_app()

    root_folder = SharePoint__get_folder_obj(target_folder_url)

    files = root_folder.get_files(recursive=recursive).execute_query_retry()
    return files


def SharePoint__upload_file(
    file_path: str, target_folder_url: str, file_name: Optional[str] = None
):

    if file_name is None:
        file_name = Path(file_path).name
    file_size = os.path.getsize(file_path)
    target_folder = SharePoint__get_folder_obj(target_folder_url)
    ctx = target_folder.context
    try:
        with open(file_path, "rb") as f:

            # if file_size < 2GB
            if file_size < 262144000:
                file_content = f.read()
                uploaded_file = target_folder.upload_file(
                    file_name, file_content
                )
                ctx.execute_query()
            # if file_size >= 2GB
            else:
                chunk_size = 10000000
                uploaded_file = target_folder.files.create_upload_session(
                    f, chunk_size
                )
                ctx.execute_query()
        print(f"[OK] File has been uploaded: {uploaded_file.serverRelativeUrl}")

    except Exception as ex:
        print(f"[ERROR] File upload error: {ex}")
        raise Exception("Upload Failed")


def SharePoint__download_file(download_folder: str, file_SP: File):

    # file_url = file_SP.properties['ServerRelativeUrl']
    file_size = int(file_SP.properties["Length"])
    file_name = file_SP.properties["Name"]

    download_path = os.path.join(download_folder, file_name)

    try:
        # Create file if not exists
        t = Path(download_path)
        t.touch(exist_ok=True)

        with open(download_path, "w+b") as local_file:
            # if file_size < 2GB
            if file_size < 2000000000:
                file = file_SP.download(local_file).execute_query_retry()
            # if file_size >= 2GB
            else:
                file = file_SP.download_session(local_file).execute_query_retry()
        print(f"[OK] File has been downloaded: {download_path}")

    except Exception as ex:
        print(f"[ERROR] File download error: {ex}")
        raise Exception("Download Failed")


def SharePoint__delete_file(file_SP: File):

    f_name = file_SP.properties["ServerRelativeUrl"]
    try:
        file_SP.delete_object().execute_query_retry()
        print(f"[OK] File has been deleted: {f_name}")
    except Exception as ex:
        print(f"[ERROR] File {f_name} delete error: {ex}")
        raise Exception("Delete Failed")


def SharePoint__move_file_to_archive(file_SP: File) -> None:

    f_name = file_SP.name
    try:
        target_folder_url: str = os.path.join(
            Path(file_SP.serverRelativeUrl).parent, "archive"
        )
        if SharePoint__get_folder_obj(target_folder_url):
            print(f"[MOVETO ARCHIVE] File {f_name} is moving to {target_folder_url}")

            file_SP.move_to_using_path(target_folder_url, 1).execute_query()

            print(f"[OK] File has been moved to: {target_folder_url}")

    except Exception as ex:
        print(f"[ERROR] File {f_name} move to {target_folder_url} error: {ex}")
        raise Exception("[MOVETO ARCHIVE ERROR]")

if __name__ == "__main__":
    print(f"{__file__}")

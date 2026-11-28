from celery import shared_task

from .processing import process_document


@shared_task
def process_document_task(doc_id):
    process_document(doc_id)

from celery import shared_task


@shared_task
def test_background_task(message):
    return f'NEXORA background task completed: {message}'
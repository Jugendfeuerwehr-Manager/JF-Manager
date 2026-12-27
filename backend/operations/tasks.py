import django_rq

from operations.confirmations import send_confirmations


@django_rq.job("default")
def send_confirmations_job(ids):
    """RQ: Einsatzbestätigungen als PDF verschicken."""
    send_confirmations(ids)

from .models import ClinicSetting


def currency(request):
    """El símbolo de moneda de la clínica, para todas las páginas."""
    symbol = ClinicSetting.objects.values_list('currency_symbol', flat=True).first()
    return {'currency_symbol': symbol or '$'}

try:
    import requests
except ImportError:
    requests = None

from decimal import Decimal

# Mapa de datos financieros por país (ISO Code: (Currency, Symbol, Tax Name, Tax Percentage))
COUNTRY_FINANCIAL_DATA = {
    'MX': ('MXN', '$', 'IVA', 16),
    'PE': ('PEN', 'S/', 'IGV', 18),
    'CO': ('COP', '$', 'IVA', 19),
    'CL': ('CLP', '$', 'IVA', 19),
    'AR': ('ARS', '$', 'IVA', 21),
    'ES': ('EUR', '€', 'IVA', 21),
    'GT': ('GTQ', 'Q', 'IVA', 12),
    'HN': ('HNL', 'L', 'ISV', 15),
    'SV': ('USD', '$', 'IVA', 13),
    'NI': ('NIO', 'C$', 'IVA', 15),
    'CR': ('CRC', '₡', 'IVA', 13),
    'PA': ('PAB', 'B/.', 'ITBMS', 7),
    'DO': ('DOP', 'RD$', 'ITBIS', 18),
    'EC': ('USD', '$', 'IVA', 12),
    'BO': ('BOB', 'Bs', 'IVA', 13),
    'PY': ('PYG', 'Gs', 'IVA', 10),
    'UY': ('UYU', '$', 'IVA', 22),
    'VE': ('VES', 'Bs.S', 'IVA', 16),
}

def get_client_ip(request):
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip

def detect_country_financials(request):
    """Detecta el país por IP y devuelve sus datos financieros sugeridos"""
    if requests is None:
        # Si la librería no está, devolvemos None en silencio para que el sistema no falle
        return None
        
    try:
        ip = get_client_ip(request)
        # Usamos una API gratuita de geolocalización
        response = requests.get(f'http://ip-api.com/json/{ip}', timeout=3).json()
        
        country_code = response.get('countryCode')
        if country_code in COUNTRY_FINANCIAL_DATA:
            data = COUNTRY_FINANCIAL_DATA[country_code]
            return {
                'country': response.get('country'),
                'currency_code': data[0],
                'currency_symbol': data[1],
                'tax_name': data[2],
                'tax_percentage': Decimal(data[3])
            }
    except Exception:
        pass
    
    return None

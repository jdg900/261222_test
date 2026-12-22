"""회원 할인율과 회원가 계산. 모든 화면이 여기의 값을 쓴다.

    {% load member %}
    {{ product.price|member_price:member_tier|won }}
"""

from django import template
from django.conf import settings

register = template.Library()


def discount_rate(tier):
    """회원 등급의 할인율(%)."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


@register.filter
def member_price(price, tier):
    """정가와 회원 등급으로 회원가(원)를 계산한다."""
    rate = discount_rate(tier)
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10  # 10원 미만 버림

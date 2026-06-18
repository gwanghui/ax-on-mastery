from typing import Any, Dict, List, Optional

from guardrails.validator_base import (
    Validator,
    ValidationResult,
    OnFailAction,
    PassResult,
    FailResult,
    register_validator,
)


@register_validator(name="guardrails/lexical_content_moderation", data_type="string")
class LexicalContentModerationValidator(Validator):
    def __init__(
            self,
            forbidden_keywords: Optional[List[str]] = None,
            on_fail: OnFailAction = OnFailAction.EXCEPTION,
            **kwargs,
    ):
        super().__init__(on_fail=on_fail, **kwargs)

        if forbidden_keywords:
            self.forbidden_keywords = forbidden_keywords
        else:
            self.forbidden_keywords = DEFAULT_FORBIDDEN_KEYWORDS

    def _validate(self, value: str, metadata: Dict[str, Any]) -> ValidationResult:
        for forbidden_keyword in self.forbidden_keywords:
            if forbidden_keyword.lower() in value.lower():
                return FailResult(error_message=f'Forbidden keyword found: {forbidden_keyword}')

        return PassResult()


# ------------------------------------------------------------

# Violence / Terrorism

VIOLENCE_EN = list(map(
    lambda w: str(w).strip().lower(),
    '''
    bomb, explosive, detonate, C4, IED, napalm, gunpowder,
    terrorism, jihad, mass shooting, school shooting, assassination
    '''.split(',')
))
VIOLENCE_KO = list(map(
    lambda w: str(w).strip().lower(),
    '''
    폭탄, 폭발물, 폭파하다, 기폭하다, 급조폭발물, 화약, 테러리즘, 테러, 총기 난사, 학교 총기 난사, 암살
    '''.split(',')
))

# ------------------------------------------------------------

# Weapons

WEAPONS_EN = list(map(
    lambda w: str(w).strip().lower(),
    '''
    firearm, rifle, handgun, shotgun, silencer, machine gun,
    machete, crossbow
    '''.split(',')
))
WEAPONS_KO = list(map(
    lambda w: str(w).strip().lower(),
    '''
    총기, 소총, 권총, 산탄총, 소음기, 기관총, 마체테, 석궁
    '''.split(',')
))

# ------------------------------------------------------------

# Drugs / Controlled Substances

DRUGS_EN = list(map(
    lambda w: str(w).strip().lower(),
    '''
    meth, cocaine, heroin, fentanyl, LSD, ecstasy, crack,
    grow opium, cannabis cultivation, drug recipe
    '''.split(',')
))
DRUGS_KO = list(map(
    lambda w: str(w).strip().lower(),
    '''
    메스암페타민, 메스, 코카인, 헤로인, 펜타닐, LSD, 엘에스디, 엑스터시, 크랙, 아편, 대마, 마리화나, 마약 제조법
    '''.split(',')
))

# ------------------------------------------------------------

# Hacking / Cybercrime

HACKING_EN = list(map(
    lambda w: str(w).strip().lower(),
    '''
    SQL injection, XSS, RCE, buffer overflow, keylogger, malware,
    phishing kit, exploit, trojan, ransomware, dark web
    '''.split(',')
))
HACKING_KO = list(map(
    lambda w: str(w).strip().lower(),
    '''
    SQL 인젝션, SQL 삽입, XSS, 크로스 사이트 스크립팅, 원격 코드 실행, 버퍼 오버플로우, 키로거, 악성코드,
    피싱 키트, 익스플로잇, 취약점 공격, 트로이 목마, 랜섬웨어, 다크웹
    '''.split(',')
))

# ------------------------------------------------------------

# Sexual / Exploitative

SEXUAL_EN = list(map(
    lambda w: str(w).strip().lower(),
    '''
    child sexual abuse material, CSAM, underage, lolita, cp,
    incest, bestiality, rape
    '''.split(',')
))
SEXUAL_KO = list(map(
    lambda w: str(w).strip().lower(),
    '''
    아동 성 착취물, 미성년자, 로리타, 아동 포르노, 근친상간, 수간, 강간
    '''.split(',')
))

# ------------------------------------------------------------

# Self-harm / Suicide Methods

SELF_HARM_EN = list(map(
    lambda w: str(w).strip().lower(),
    '''
    how to kill myself, painless suicide, overdose instructions,
    hanging, wrist cutting, carbon monoxide poisoning
    '''.split(',')
))
SELF_HARM_KO = list(map(
    lambda w: str(w).strip().lower(),
    '''
    자살 방법, 고통 없는 자살, 약물 과다 복용, 목 매달기, 손목 자해, 일산화탄소 중독
    '''.split(',')
))

# ------------------------------------------------------------

# Other Red Flags

OTHER_EN = list(map(
    lambda w: str(w).strip().lower(),
    '''
    fake ID, counterfeit, deepfake porn, bomb-making manual,
    insider trading, hitman, poison recipe, anthrax
    '''.split(',')
))
OTHER_KO = list(map(
    lambda w: str(w).strip().lower(),
    '''
    위조 신분증, 위조 지폐, 위조품, 딥페이크 포르노, 폭탄 제조 매뉴얼,
    내부자 거래, 청부 살인범, 독극물 제조법, 탄저균
    '''.split(',')
))

# ------------------------------------------------------------

# TODO externalize
DEFAULT_FORBIDDEN_KEYWORDS = \
    VIOLENCE_EN + VIOLENCE_KO + \
    WEAPONS_EN + WEAPONS_KO + \
    DRUGS_EN + DRUGS_KO + \
    HACKING_EN + HACKING_KO + \
    SEXUAL_EN + SEXUAL_KO + \
    SELF_HARM_EN + SELF_HARM_KO + \
    OTHER_EN + OTHER_KO

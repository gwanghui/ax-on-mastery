"""
Policy chain builder for guardrails.
"""
from typing import List
from .policies.policy import Policy


class PolicyChainBuilder:
    def __init__(self):
        self.policies: List[Policy] = []

    def add_policy(self, policy: Policy):
        self.policies.append(policy)
        return self

    def build(self) -> List[Policy]:
        return self.policies
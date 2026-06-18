def to_bool(value):
		"""boolean으로 변환"""
		if isinstance(value, bool):
				return value
		if isinstance(value, str):
				return value.lower() in ("true", "1", "yes", "y", "on")
		return bool(value)
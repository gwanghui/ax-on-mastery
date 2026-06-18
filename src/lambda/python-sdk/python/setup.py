from setuptools import setup, find_packages

setup(
    name="genai-core",
    version="0.1.0",
    description="GenAI Core SDK for AX on Mastery",
    packages=find_packages(),
    python_requires=">=3.10",
    install_requires=[
        # Core dependencies are managed by Lambda layers
        # This is for editable install in development only
    ],
)

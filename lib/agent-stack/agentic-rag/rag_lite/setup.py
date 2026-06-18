"""Setup script for rag_lite"""
from setuptools import setup, find_packages

setup(
    name="rag-lite",
    version="0.1.0",
    description="Lightweight RAG library for AWS Bedrock AgentCore Runtime",
    author="AWS ProServe",
    license="MIT",
    packages=find_packages(where="."),
    package_dir={"": "."},
    python_requires=">=3.11",
    install_requires=[
        "boto3>=1.34.0",
        "opensearch-py>=2.4.0",
        "langchain-core>=0.1.0",
        "pydantic>=2.5.0",
    ],
)

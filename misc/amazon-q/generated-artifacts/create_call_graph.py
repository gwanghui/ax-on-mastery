#!/usr/bin/env python3

from diagrams import Diagram, Cluster, Edge
from diagrams.aws.compute import Lambda
from diagrams.aws.database import DynamodbTable
from diagrams.aws.storage import S3
from diagrams.aws.ml import Bedrock, Sagemaker
from diagrams.generic.blank import Blank as Generic

def create_langchain_call_graph():
    with Diagram("LangChain LLM Application - Detailed Call Graph", 
                 show=False, 
                 direction="TB", 
                 filename="langchain_call_graph",
                 graph_attr={"size": "20,24", "dpi": "300"}):
        
        # AWS Services
        with Cluster("AWS Services"):
            bedrock = Bedrock("Amazon Bedrock\n(LLM Models)")
            dynamodb = DynamodbTable("DynamoDB\n(Chat Sessions)")
            s3 = S3("S3\n(Documents)")
            lambda_guardrails = Lambda("Internal Guardrails\nLambda")
            opensearch = Generic("OpenSearch\n(Vector Database)")
        
        # External APIs
        with Cluster("External APIs"):
            openai_api = Generic("OpenAI API")
            anthropic_api = Generic("Anthropic API")
        
        # Lambda Entry Point
        with Cluster("Lambda Handler (index.py)"):
            lambda_handler = Lambda("handler(event, context)")
            batch_processor = Generic("BatchProcessor")
            record_handler = Generic("record_handler()")
            handle_run = Generic("handle_run()")
            on_llm_new_token = Generic("on_llm_new_token()")
        
        # Registry System
        with Cluster("Adapter Registry"):
            registry = Generic("genai_core.registry")
            get_adapter = Generic("get_adapter()")
        
        # Base Adapter Class
        with Cluster("Base Adapter (base/base.py)"):
            model_adapter = Generic("ModelAdapter\n(Abstract Base)")
            llm_start_handler = Generic("LLMStartHandler\n(Callbacks)")
            
            # Main execution methods
            run_main = Generic("run()")
            run_chain_v2 = Generic("run_with_chain_v2()\n(Modern RAG)")
            run_chain_v1 = Generic("run_with_chain()\n(Legacy)")
            
            # Guardrails
            apply_bedrock_guardrails = Generic("apply_bedrock_guardrails()")
            apply_internal_guardrails = Generic("apply_internal_guardrails()")
            
            # RAG Components
            create_retrieval_chain = Generic("create_retrieval_chain_with_options()")
            
            # Utilities
            get_llm = Generic("get_llm()")
            get_memory = Generic("get_memory()")
            get_history = Generic("get_chat_history()")
        
        # Concrete Adapters
        with Cluster("Concrete Adapters"):
            bedrock_adapter = Generic("BedrockChatAdapter")
            openai_adapter = Generic("GPTAdapter")
            sagemaker_adapter = Sagemaker("SageMaker Adapters")
            azure_adapter = Generic("AzureGPTAdapter")
        
        # LangChain Components
        with Cluster("LangChain Framework"):
            # Chains
            conversation_chain = Generic("ConversationChain")
            retrieval_chain = Generic("ConversationalRetrievalChain")
            create_retrieval_chain_lc = Generic("create_retrieval_chain")
            
            # Memory & History
            buffer_memory = Generic("ConversationBufferMemory")
            dynamo_history = Generic("DynamoDBChatMessageHistory")
            
            # Retrievers
            workspace_retriever = Generic("WorkspaceRetriever")
            history_aware_retriever = Generic("create_history_aware_retriever")
            
            # Advanced RAG
            query_expander = Generic("QueryExpander")
            search_collector = Generic("SearchResultCollector")
            
            # LLMs
            bedrock_llm = Generic("ChatBedrockConverse")
            openai_llm = Generic("ChatOpenAI")
            
            # Prompts
            prompt_template = Generic("PromptTemplate")
            qa_prompt = Generic("QA_PROMPT")
            
            # Execution
            runnable_history = Generic("RunnableWithMessageHistory")
        
        # WebSocket Communication
        with Cluster("WebSocket Communication"):
            websocket = Generic("send_to_client()")
            chatbot_actions = Generic("ChatbotAction")
        
        # Main Execution Flow
        lambda_handler >> batch_processor >> record_handler >> handle_run
        
        # Adapter Selection
        handle_run >> registry >> get_adapter >> model_adapter
        
        # Adapter Inheritance
        model_adapter >> bedrock_adapter
        model_adapter >> openai_adapter
        model_adapter >> sagemaker_adapter
        model_adapter >> azure_adapter
        
        # Core Execution
        handle_run >> run_main
        run_main >> apply_bedrock_guardrails
        run_main >> apply_internal_guardrails
        run_main >> run_chain_v2
        run_main >> run_chain_v1
        
        # Modern RAG Flow
        run_chain_v2 >> create_retrieval_chain
        create_retrieval_chain >> workspace_retriever
        create_retrieval_chain >> history_aware_retriever
        create_retrieval_chain >> create_retrieval_chain_lc
        create_retrieval_chain >> query_expander
        create_retrieval_chain >> search_collector
        
        # Legacy Flow
        run_chain_v1 >> conversation_chain
        run_chain_v1 >> retrieval_chain
        
        # LLM Setup
        model_adapter >> get_llm >> bedrock_llm
        get_llm >> openai_llm
        model_adapter >> get_memory >> buffer_memory
        model_adapter >> get_history >> dynamo_history
        
        # Chain Execution
        conversation_chain >> runnable_history
        create_retrieval_chain_lc >> runnable_history
        
        # Callbacks
        model_adapter >> llm_start_handler >> on_llm_new_token >> websocket
        
        # External Connections
        bedrock_adapter >> bedrock
        openai_adapter >> openai_api
        sagemaker_adapter >> anthropic_api
        
        apply_bedrock_guardrails >> bedrock
        apply_internal_guardrails >> lambda_guardrails
        
        dynamo_history >> dynamodb
        workspace_retriever >> opensearch
        workspace_retriever >> s3
        
        # Prompts
        conversation_chain >> prompt_template
        retrieval_chain >> qa_prompt
        
        # WebSocket
        websocket >> chatbot_actions
        handle_run >> websocket

if __name__ == "__main__":
    create_langchain_call_graph()
    print("Call graph diagram created successfully!")

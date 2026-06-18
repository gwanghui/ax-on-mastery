# RAG-Anything: Complete Technical Documentation

## Executive Summary

RAG-Anything is an **All-in-One Multimodal RAG Framework** built on LightRAG that processes documents containing text, images, tables, equations, and other content types. It uses **MinerU** or **Docling** parsers for document extraction, specialized modal processors for content analysis, and a multimodal knowledge graph for intelligent retrieval.

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [Document Parsing &amp; Layout Detection](#2-document-parsing--layout-detection)
3. [Table Data Processing](#3-table-data-processing)
4. [Image Data Processing](#4-image-data-processing)
5. [Scanned Documents &amp; OCR](#5-scanned-documents--ocr)
6. [Multimodal Content Processing Pipeline](#6-multimodal-content-processing-pipeline)
7. [Knowledge Graph Construction](#7-knowledge-graph-construction)
8. [Query &amp; Retrieval Mechanisms](#8-query--retrieval-mechanisms)
9. [Configuration &amp; Settings](#9-configuration--settings)
10. [Technical Implementation Details](#10-technical-implementation-details)

---

## 1. Architecture Overview

### 1.1 System Components

RAG-Anything consists of five main stages:

```
Document Input → Parsing → Content Analysis → Knowledge Graph → Retrieval
```

**Core Components:**

- **Parser Layer**: MinerU/Docling for document extraction
- **Modal Processors**: Specialized analyzers for different content types
- **Context Extractor**: Provides surrounding content for better analysis
- **Knowledge Graph**: Multimodal entity and relationship storage
- **Retrieval Engine**: Hybrid vector-graph search system

### 1.2 Processing Flow

```python
# High-level workflow
1. Document Parsing (MinerU/Docling)
   ├── Layout detection
   ├── Content segmentation
   └── Format conversion

2. Content Classification
   ├── Text chunks
   ├── Images
   ├── Tables
   └── Equations

3. Multimodal Processing
   ├── Vision model for images
   ├── LLM for tables/equations
   └── Context-aware analysis

4. Knowledge Graph Construction
   ├── Entity extraction
   ├── Relationship mapping
   └── Cross-modal linking

5. Intelligent Retrieval
   ├── Vector similarity search
   ├── Graph traversal
   └── Multimodal ranking
```

---

## 2. Document Parsing & Layout Detection

### 2.1 Parser Options

RAG-Anything supports **two parsers**:

#### **MinerU Parser** (Default)

- **Strengths**: Powerful OCR, table extraction, GPU acceleration
- **Supported Formats**: PDF, images (PNG, JPG, BMP, TIFF, GIF, WebP), Office docs
- **Layout Detection**: Advanced layout analysis with structure preservation
- **Backend Options**: `pipeline`, `vlm-transformers`, `vlm-sglang-engine`, `vlm-sglang-client`

#### **Docling Parser**

- **Strengths**: Better Office document handling, HTML support
- **Supported Formats**: PDF, Office documents, HTML
- **Layout Detection**: Native document structure preservation

### 2.2 Layout Detection Mechanism

**MinerU Layout Detection Process:**

```python
# MinerU automatically detects:
1. Document Structure
   - Headers (H1, H2, H3 levels)
   - Paragraphs
   - Lists and bullets
   - Sections and subsections

2. Visual Elements
   - Images and figures
   - Tables and charts
   - Equations and formulas
   - Diagrams and illustrations

3. Spatial Relationships
   - Element positioning (page_idx)
   - Reading order
   - Hierarchical structure
   - Cross-references
```

**Output Format:**

```json
[
  {
    "type": "text",
    "text": "Introduction section content...",
    "text_level": 1,  // Header level
    "page_idx": 0     // Page number
  },
  {
    "type": "image",
    "img_path": "/absolute/path/to/figure1.jpg",
    "image_caption": ["Figure 1: System Architecture"],
    "image_footnote": ["Source: Authors"],
    "page_idx": 1
  },
  {
    "type": "table",
    "table_body": "| Method | Accuracy |\n|--------|----------|\n| Ours | 95.2% |",
    "table_caption": ["Table 1: Results"],
    "table_footnote": ["Test dataset"],
    "img_path": "/path/to/table_image.jpg",  // Visual representation
    "page_idx": 2
  }
]
```

### 2.3 Parse Methods

RAG-Anything supports **three parsing methods**:

#### **1. Auto Mode** (`method="auto"`)

- **Best for**: General documents with mixed content
- **Behavior**: Automatically selects optimal parsing strategy
- **Use case**: Default choice for most documents

#### **2. OCR Mode** (`method="ocr"`)

- **Best for**: Scanned documents, images with text
- **Behavior**: Forces OCR processing for all content
- **Use case**: Scanned PDFs, photos of documents, handwritten text

#### **3. Text Mode** (`method="txt"`)

- **Best for**: Digital PDFs with embedded text
- **Behavior**: Extracts text directly without OCR
- **Use case**: Born-digital documents, faster processing

```python
# Configuration example
await rag.process_document_complete(
    file_path="document.pdf",
    parse_method="auto",  # or "ocr", "txt"
    lang="en",            # Language for OCR optimization
    device="cuda:0"       # GPU acceleration
)
```

---

## 3. Table Data Processing

### 3.1 Table Detection & Extraction

**MinerU Table Processing:**

```python
# Automatic table detection
1. Visual Detection
   - Identifies table boundaries
   - Detects cell structures
   - Recognizes merged cells
   - Preserves formatting

2. Content Extraction
   - Extracts cell text via OCR
   - Maintains row/column structure
   - Converts to markdown format
   - Captures table images

3. Metadata Extraction
   - Table captions
   - Footnotes
   - Column headers
   - Page location
```

### 3.2 Table Analysis Pipeline

```python
# TableModalProcessor workflow
class TableModalProcessor:
    async def process_multimodal_content(self, table_content):
        # 1. Parse table structure
        table_data = {
            "table_body": "| Header1 | Header2 |\n|---------|---------|...",
            "table_caption": ["Performance Comparison"],
            "table_footnote": ["Results on test set"],
            "img_path": "/path/to/table_visual.jpg"
        }
      
        # 2. Extract context (surrounding text)
        context = self._get_context_for_item(item_info)
      
        # 3. Build analysis prompt with context
        prompt = f"""
        Context: {context}
      
        Analyze this table:
        - Structure: {table_data['table_body']}
        - Caption: {table_data['table_caption']}
      
        Provide:
        - Column meanings
        - Key patterns and trends
        - Statistical insights
        - Relationships to context
        """
      
        # 4. LLM analysis
        response = await self.llm_model_func(prompt)
      
        # 5. Create knowledge graph entity
        entity = {
            "entity_name": "Performance_Comparison_Table",
            "entity_type": "table",
            "summary": "Comparison of method accuracies..."
        }
      
        # 6. Store in knowledge graph
        await self._create_entity_and_chunk(...)
```

### 3.3 Table Content Format

**Stored Table Chunk:**

```python
# Template from PROMPTS["table_chunk"]
"""
=== TABLE CONTENT ===
Table Image Path: {table_img_path}
Table Caption: {table_caption}
Table Body:
{table_body}
Table Footnote: {table_footnote}

Enhanced Analysis:
{enhanced_caption}  # LLM-generated insights
"""
```

**Table Analysis Capabilities:**

- ✅ Structure recognition (rows, columns, headers)
- ✅ Data pattern identification
- ✅ Statistical trend analysis
- ✅ Cross-column relationship detection
- ✅ Context-aware interpretation
- ✅ Numerical data extraction

---

## 4. Image Data Processing

### 4.1 Image Detection & Extraction

**Supported Image Formats:**

- **Native**: PNG, JPEG, JPG
- **Converted**: BMP, TIFF, TIF, GIF, WebP (auto-converted to PNG)

**Image Processing Flow:**

```python
# ImageModalProcessor workflow
1. Image Detection
   - MinerU identifies images in documents
   - Extracts to separate files
   - Captures captions and footnotes
   - Records page location

2. Format Conversion (if needed)
   - BMP/TIFF/GIF/WebP → PNG
   - Handles transparency
   - Preserves quality
   - Uses PIL/Pillow

3. Base64 Encoding
   - Converts image to base64
   - Prepares for vision model
   - Handles large images
```

### 4.2 Vision Model Analysis

**Image Analysis Process:**

```python
class ImageModalProcessor:
    async def generate_description_only(self, image_content, item_info):
        # 1. Validate image path
        image_path = content_data.get("img_path")
        if not Path(image_path).exists():
            raise FileNotFoundError(f"Image not found: {image_path}")
      
        # 2. Extract surrounding context
        context = self._get_context_for_item(item_info)
        # Context includes text from nearby pages/chunks
      
        # 3. Build vision prompt with context
        vision_prompt = f"""
        Context from document: {context}
      
        Analyze this image:
        - Overall composition and layout
        - Objects, people, text, visual elements
        - Relationships between elements
        - Colors, lighting, style
        - Technical details (charts, diagrams)
        - Connection to surrounding content
      
        Image metadata:
        - Path: {image_path}
        - Captions: {captions}
        - Footnotes: {footnotes}
        """
      
        # 4. Encode image to base64
        image_base64 = self._encode_image_to_base64(image_path)
      
        # 5. Call vision model (e.g., GPT-4o, GPT-4-Vision)
        response = await self.vision_model_func(
            vision_prompt,
            image_data=image_base64,
            system_prompt="You are an expert image analyst..."
        )
      
        # 6. Parse JSON response
        result = {
            "detailed_description": "Comprehensive visual analysis...",
            "entity_info": {
                "entity_name": "System_Architecture_Diagram",
                "entity_type": "image",
                "summary": "Diagram showing system components..."
            }
        }
      
        return result
```

### 4.3 Image Content Format

**Stored Image Chunk:**

```python
# Template from PROMPTS["image_chunk"]
"""
=== IMAGE CONTENT ===
Image Path: {image_path}
Image Captions: {captions}
Image Footnotes: {footnotes}

Enhanced Visual Description:
{enhanced_caption}  # Vision model analysis
"""
```

**Image Analysis Capabilities:**

- ✅ Object detection and identification
- ✅ Text recognition (OCR within images)
- ✅ Chart/diagram interpretation
- ✅ Spatial relationship understanding
- ✅ Color and style analysis
- ✅ Context-aware description
- ✅ Technical diagram parsing

---

## 5. Scanned Documents & OCR

### 5.1 OCR Processing

**RAG-Anything handles scanned documents through:**

#### **Method 1: OCR Parse Mode**

```python
# Force OCR processing
await rag.process_document_complete(
    file_path="scanned_document.pdf",
    parse_method="ocr",  # Forces OCR
    lang="en",           # Language optimization
    device="cuda:0"      # GPU acceleration
)
```

**OCR Capabilities:**

- ✅ Scanned PDFs
- ✅ Image-based documents
- ✅ Photos of documents
- ✅ Screenshots
- ✅ Handwritten text (limited)
- ✅ Multi-language support

#### **Method 2: Image Processing**

```python
# Process scanned images directly
await rag.process_document_complete(
    file_path="scanned_page.jpg",  # Automatically uses OCR
    lang="ch"  # Chinese OCR optimization
)
```

### 5.2 OCR Language Support

**Supported Languages:**

```python
# Language codes for OCR optimization
lang_codes = {
    "en": "English",
    "ch": "Chinese",
    "ja": "Japanese",
    "ko": "Korean",
    "de": "German",
    "fr": "French",
    "es": "Spanish",
    # ... and more
}

# Usage
await rag.process_document_complete(
    file_path="document.pdf",
    parse_method="ocr",
    lang="ch"  # Optimizes OCR for Chinese
)
```

### 5.3 Scanned Document Workflow

```python
# Complete scanned document processing
1. Document Input
   - Scanned PDF or image file
   - Multiple pages supported

2. OCR Processing (MinerU)
   - Text extraction via OCR
   - Layout detection
   - Table recognition
   - Image extraction

3. Content Structuring
   - Converts to content_list format
   - Preserves layout structure
   - Maintains page order

4. Multimodal Analysis
   - Text chunks processed
   - Images analyzed with vision model
   - Tables interpreted with LLM

5. Knowledge Graph Storage
   - Entities extracted
   - Relationships mapped
   - Searchable index created
```

### 5.4 Quality Optimization for Scanned Documents

```python
# Best practices for scanned documents
config = RAGAnythingConfig(
    parse_method="ocr",           # Force OCR
    enable_image_processing=True,  # Process embedded images
    enable_table_processing=True,  # Extract tables
    context_window=2,              # More context for better accuracy
    max_context_tokens=3000        # Larger context window
)

await rag.process_document_complete(
    file_path="scanned.pdf",
    parse_method="ocr",
    lang="en",              # Language optimization
    device="cuda:0",        # GPU acceleration
    backend="pipeline",     # Best backend for OCR
    formula=True,           # Extract formulas
    table=True              # Extract tables
)
```

---

## 6. Multimodal Content Processing Pipeline

### 6.1 Processing Architecture

```python
# Two-stage processing pipeline
Stage 1: Text Processing (LightRAG)
├── Text chunking
├── Entity extraction
├── Relationship mapping
└── Vector embedding

Stage 2: Multimodal Processing (RAGAnything)
├── Image analysis (Vision Model)
├── Table analysis (LLM)
├── Equation parsing (LLM)
└── Generic content handling
```

### 6.2 Context-Aware Processing

**Context Extraction System:**

```python
class ContextExtractor:
    def extract_context(self, content_source, item_info, format):
        """
        Extract surrounding context for multimodal items
      
        Args:
            content_source: Full document content list
            item_info: {
                "page_idx": 2,    # Page number
                "index": 5,       # Item index
                "type": "image"   # Content type
            }
            format: "minerU", "text_chunks", or "auto"
      
        Returns:
            Contextual text from surrounding pages/chunks
        """
      
        # Page-based context extraction
        if self.config.context_mode == "page":
            # Get text from nearby pages
            target_page = item_info["page_idx"]
            window = self.config.context_window  # e.g., 1
          
            context_pages = range(
                max(0, target_page - window),
                target_page + window + 1
            )
          
            # Extract text from these pages
            context_text = self._extract_text_from_pages(
                content_source, context_pages
            )
      
        # Chunk-based context extraction
        elif self.config.context_mode == "chunk":
            # Get surrounding content items
            target_index = item_info["index"]
            window = self.config.context_window
          
            context_items = content_source[
                max(0, target_index - window):
                target_index + window + 1
            ]
          
            context_text = self._extract_text_from_items(context_items)
      
        # Token-aware truncation
        context_text = self._truncate_to_token_limit(
            context_text,
            max_tokens=self.config.max_context_tokens
        )
      
        return context_text
```

**Context Configuration:**

```python
# Context extraction settings
config = RAGAnythingConfig(
    context_window=2,              # Pages/chunks before and after
    context_mode="page",           # "page" or "chunk"
    max_context_tokens=2000,       # Token limit
    include_headers=True,          # Include document headers
    include_captions=True,         # Include image/table captions
    context_filter_content_types=["text"]  # Content types to include
)
```

### 6.3 Batch Processing

**Efficient Multimodal Processing:**

```python
# Batch processing workflow
async def _process_multimodal_content_batch_type_aware(
    self, multimodal_items, file_path, doc_id
):
    # Group items by type
    items_by_type = {
        "image": [],
        "table": [],
        "equation": [],
        "generic": []
    }
  
    for item in multimodal_items:
        content_type = item.get("type", "generic")
        items_by_type[content_type].append(item)
  
    # Stage 1: Generate descriptions (parallel)
    all_descriptions = []
    for content_type, items in items_by_type.items():
        processor = get_processor_for_type(
            self.modal_processors, content_type
        )
      
        # Parallel description generation
        descriptions = await asyncio.gather(*[
            processor.generate_description_only(
                item, content_type, item_info, entity_name
            )
            for item in items
        ])
      
        all_descriptions.extend(descriptions)
  
    # Stage 2: Entity and relationship extraction (sequential)
    for description, entity_info in all_descriptions:
        await self._create_entity_and_chunk(
            description, entity_info, file_path, doc_id
        )
```

---

## 7. Knowledge Graph Construction

### 7.1 Multimodal Entity Creation

**Entity Types:**

```python
# Entity structure
entity = {
    "entity_id": "System_Architecture_Diagram_(image)",
    "entity_type": "image",  # or "table", "equation", "text"
    "description": "Detailed analysis of the content...",
    "source_id": "chunk-abc123",
    "file_path": "research_paper.pdf",
    "created_at": 1234567890
}
```

**Entity Creation Process:**

```python
async def _create_entity_and_chunk(
    self, modal_chunk, entity_info, file_path, doc_id, chunk_order_index
):
    # 1. Create text chunk
    chunk_id = compute_mdhash_id(modal_chunk, prefix="chunk-")
    chunk_data = {
        "tokens": len(self.tokenizer.encode(modal_chunk)),
        "content": modal_chunk,
        "chunk_order_index": chunk_order_index,
        "full_doc_id": doc_id,
        "file_path": file_path
    }
    await self.text_chunks_db.upsert({chunk_id: chunk_data})
  
    # 2. Store in vector database
    await self.chunks_vdb.upsert({
        chunk_id: {
            "content": modal_chunk,
            "full_doc_id": doc_id,
            "tokens": chunk_data["tokens"],
            "chunk_order_index": chunk_order_index,
            "file_path": file_path
        }
    })
  
    # 3. Create entity node
    node_data = {
        "entity_id": entity_info["entity_name"],
        "entity_type": entity_info["entity_type"],
        "description": entity_info["summary"],
        "source_id": chunk_id,
        "file_path": file_path
    }
    await self.knowledge_graph_inst.upsert_node(
        entity_info["entity_name"], node_data
    )
  
    # 4. Insert into entity vector database
    await self.entities_vdb.upsert({
        entity_id: {
            "entity_name": entity_info["entity_name"],
            "entity_type": entity_info["entity_type"],
            "content": f"{entity_name}\n{summary}",
            "source_id": chunk_id,
            "file_path": file_path
        }
    })
  
    # 5. Extract relationships
    await self._process_chunk_for_extraction(chunk_id, entity_name)
```

### 7.2 Cross-Modal Relationships

**Relationship Types:**

```python
# Automatic relationship creation
1. "belongs_to" relationships
   - Extracted entities → Multimodal entity
   - Example: "ResNet_Model" belongs_to "Architecture_Diagram_(image)"

2. Semantic relationships
   - Extracted via LLM from content
   - Example: "Method_A" compares_with "Method_B"

3. Hierarchical relationships
   - Document structure preservation
   - Example: "Section_2" contains "Figure_1"
```

**Relationship Storage:**

```python
# Relationship data structure
relation_data = {
    "description": "Entity X belongs to Image Y",
    "keywords": "belongs_to,part_of,contained_in",
    "source_id": chunk_id,
    "weight": 10.0,  # Relationship strength
    "file_path": file_path
}

# Store in graph
await self.knowledge_graph_inst.upsert_edge(
    source_entity, target_entity, relation_data
)

# Store in vector database
await self.relationships_vdb.upsert({
    relation_id: {
        "src_id": source_entity,
        "tgt_id": target_entity,
        "keywords": relation_data["keywords"],
        "content": f"{keywords}\t{source}\n{target}\n{description}",
        "source_id": chunk_id,
        "file_path": file_path
    }
})
```

### 7.3 Knowledge Graph Structure

```
Document: research_paper.pdf
│
├── Text Entities
│   ├── "Deep_Learning_Method"
│   ├── "Experimental_Setup"
│   └── "Performance_Metrics"
│
├── Image Entities
│   ├── "System_Architecture_Diagram_(image)"
│   │   └── belongs_to: ["ResNet_Model", "Transformer_Block"]
│   └── "Results_Visualization_(image)"
│       └── belongs_to: ["Accuracy_Curve", "Loss_Function"]
│
├── Table Entities
│   ├── "Performance_Comparison_Table_(table)"
│   │   └── belongs_to: ["Method_A", "Method_B", "Baseline"]
│   └── "Dataset_Statistics_(table)"
│
└── Equation Entities
    └── "Loss_Function_Formula_(equation)"
        └── belongs_to: ["Cross_Entropy", "Regularization_Term"]
```

---

## 8. Query & Retrieval Mechanisms

### 8.1 Query Types

RAG-Anything supports **three query modes**:

#### **1. Pure Text Query** (Standard LightRAG)

```python
# Direct knowledge base search
result = await rag.aquery(
    "What are the main findings?",
    mode="hybrid"  # or "local", "global", "naive"
)
```

**Query Modes:**

- **`naive`**: Simple vector similarity search
- **`local`**: Entity-focused retrieval
- **`global`**: Community-based retrieval
- **`hybrid`**: Combines local and global (recommended)

#### **2. VLM-Enhanced Query** (Vision-Language Model)

```python
# Automatically analyzes images in retrieved context
result = await rag.aquery(
    "Analyze the charts and figures in the document",
    mode="hybrid",
    vlm_enhanced=True  # Auto-enabled if vision_model_func provided
)
```

**VLM Enhancement Process:**

```python
async def aquery_vlm_enhanced(self, query, mode="mix"):
    # 1. Retrieve context from LightRAG
    raw_prompt = await self.lightrag.aquery(
        query, param=QueryParam(mode=mode, only_need_prompt=True)
    )
  
    # 2. Extract image paths from context
    image_paths = self._extract_image_paths(raw_prompt)
  
    # 3. Load and encode images as base64
    images_base64 = []
    for img_path in image_paths:
        if Path(img_path).exists():
            images_base64.append(
                self._encode_image_to_base64(img_path)
            )
  
    # 4. Build multimodal message format
    messages = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": f"Query: {query}\n\nContext: {raw_prompt}"},
                *[
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{img}"}
                    }
                    for img in images_base64
                ]
            ]
        }
    ]
  
    # 5. Call VLM for comprehensive analysis
    result = await self.vision_model_func(messages=messages)
  
    return result
```

#### **3. Multimodal Query** (With Specific Content)

```python
# Query with additional multimodal content
result = await rag.aquery_with_multimodal(
    "Compare this table with document content",
    multimodal_content=[{
        "type": "table",
        "table_data": "| Method | Accuracy |\n|--------|----------|\n...",
        "table_caption": "New results"
    }],
    mode="hybrid"
)
```

**Multimodal Query Process:**

```python
async def aquery_with_multimodal(self, query, multimodal_content, mode):
    # 1. Process multimodal content
    enhanced_query_parts = [f"User query: {query}"]
  
    for content in multimodal_content:
        content_type = content.get("type")
        processor = get_processor_for_type(
            self.modal_processors, content_type
        )
      
        # Generate description
        if content_type == "image":
            description = await self._describe_image_for_query(
                processor, content
            )
        elif content_type == "table":
            description = await self._describe_table_for_query(
                processor, content
            )
        elif content_type == "equation":
            description = await self._describe_equation_for_query(
                processor, content
            )
      
        enhanced_query_parts.append(
            f"\nRelated {content_type}: {description}"
        )
  
    # 2. Build enhanced query
    enhanced_query = "\n".join(enhanced_query_parts)
    enhanced_query += "\n\nPlease answer based on both the provided content and the knowledge base."
  
    # 3. Execute query
    result = await self.lightrag.aquery(
        enhanced_query, param=QueryParam(mode=mode)
    )
  
    return result
```

### 8.2 Retrieval Architecture

**Hybrid Retrieval System:**

```python
# Vector-Graph Fusion Retrieval
1. Vector Similarity Search
   ├── Chunk embeddings
   ├── Entity embeddings
   └── Relationship embeddings

2. Graph Traversal
   ├── Entity relationships
   ├── Multimodal connections
   └── Hierarchical structure

3. Modality-Aware Ranking
   ├── Content type relevance
   ├── Semantic similarity
   └── Structural importance

4. Result Fusion
   ├── Combine vector and graph results
   ├── Apply modality-specific weights
   └── Generate final context
```

---

## 9. Configuration & Settings

### 9.1 RAGAnythingConfig Parameters

```python
from raganything import RAGAnythingConfig

config = RAGAnythingConfig(
    # === Directory Configuration ===
    working_dir="./rag_storage",           # RAG storage directory
    parser_output_dir="./output",          # Parser output directory
  
    # === Parser Configuration ===
    parser="mineru",                       # "mineru" or "docling"
    parse_method="auto",                   # "auto", "ocr", or "txt"
    display_content_stats=True,            # Show parsing statistics
  
    # === Multimodal Processing ===
    enable_image_processing=True,          # Enable image analysis
    enable_table_processing=True,          # Enable table analysis
    enable_equation_processing=True,       # Enable equation parsing
  
    # === Batch Processing ===
    max_concurrent_files=1,                # Concurrent file processing
    supported_file_extensions=[            # Supported formats
        ".pdf", ".jpg", ".png", ".docx", ".pptx", ".xlsx", ".txt", ".md"
    ],
    recursive_folder_processing=True,      # Recursive folder scan
  
    # === Context Extraction ===
    context_window=1,                      # Context window size
    context_mode="page",                   # "page" or "chunk"
    max_context_tokens=2000,               # Max context tokens
    include_headers=True,                  # Include headers
    include_captions=True,                 # Include captions
    context_filter_content_types=["text"], # Content types for context
    content_format="minerU"                # Content format
)
```

### 9.2 Environment Variables

```bash
# Create .env file
OPENAI_API_KEY=your_api_key
OPENAI_BASE_URL=https://api.openai.com/v1

# Parser settings
PARSER=mineru
PARSE_METHOD=auto
OUTPUT_DIR=./output

# Multimodal processing
ENABLE_IMAGE_PROCESSING=true
ENABLE_TABLE_PROCESSING=true
ENABLE_EQUATION_PROCESSING=true

# Context extraction
CONTEXT_WINDOW=2
CONTEXT_MODE=page
MAX_CONTEXT_TOKENS=3000
INCLUDE_HEADERS=true
INCLUDE_CAPTIONS=true
CONTEXT_FILTER_CONTENT_TYPES=text,image
```

### 9.3 Advanced Parsing Options

```python
# MinerU advanced configuration
await rag.process_document_complete(
    file_path="document.pdf",
    parse_method="auto",
  
    # Language and device
    lang="en",              # OCR language: "en", "ch", "ja", etc.
    device="cuda:0",        # "cpu", "cuda", "cuda:0", "npu", "mps"
  
    # Page range
    start_page=0,           # Starting page (0-based)
    end_page=10,            # Ending page (0-based)
  
    # Feature toggles
    formula=True,           # Enable formula extraction
    table=True,             # Enable table extraction
  
    # Backend selection
    backend="pipeline",     # "pipeline", "vlm-transformers", 
                           # "vlm-sglang-engine", "vlm-sglang-client"
  
    # Model source
    source="huggingface",   # "huggingface", "modelscope", "local"
  
    # VLM service (if using vlm-sglang-client)
    # vlm_url="http://127.0.0.1:3000"
)
```

---

## 10. Technical Implementation Details

### 10.1 Modal Processor Architecture

```python
# Base processor structure
class BaseModalProcessor:
    def __init__(self, lightrag, modal_caption_func, context_extractor):
        self.lightrag = lightrag
        self.modal_caption_func = modal_caption_func
        self.context_extractor = context_extractor
      
        # LightRAG storage instances
        self.text_chunks_db = lightrag.text_chunks
        self.chunks_vdb = lightrag.chunks_vdb
        self.entities_vdb = lightrag.entities_vdb
        self.relationships_vdb = lightrag.relationships_vdb
        self.knowledge_graph_inst = lightrag.chunk_entity_relation_graph
      
        # Configuration
        self.embedding_func = lightrag.embedding_func
        self.llm_model_func = lightrag.llm_model_func
        self.tokenizer = lightrag.tokenizer
  
    async def generate_description_only(self, modal_content, content_type, item_info):
        """Stage 1: Generate description without entity extraction"""
        raise NotImplementedError
  
    async def process_multimodal_content(self, modal_content, content_type, file_path):
        """Complete processing: description + entity + relationships"""
        # 1. Generate description
        description, entity_info = await self.generate_description_only(...)
      
        # 2. Create entity and chunk
        return await self._create_entity_and_chunk(...)
```

### 10.2 Content List Format

**Standard Content List Structure:**

```json
[
  {
    "type": "text",
    "text": "Document text content...",
    "text_level": 1,
    "page_idx": 0
  },
  {
    "type": "image",
    "img_path": "/absolute/path/to/image.jpg",
    "image_caption": ["Figure 1: Caption"],
    "image_footnote": ["Footnote text"],
    "page_idx": 1
  },
  {
    "type": "table",
    "table_body": "| Col1 | Col2 |\n|------|------|\n| A | B |",
    "table_caption": ["Table 1: Caption"],
    "table_footnote": ["Note"],
    "img_path": "/path/to/table_visual.jpg",
    "page_idx": 2
  },
  {
    "type": "equation",
    "latex": "E = mc^2",
    "text": "Energy-mass equivalence",
    "text_format": "latex",
    "page_idx": 3
  }
]
```

### 10.3 Processing Workflow

```python
# Complete document processing workflow
async def process_document_complete(self, file_path, output_dir, parse_method):
    # 1. Parse document
    content_list = await self.parse_document(
        file_path, output_dir, parse_method
    )
  
    # 2. Set content source for context extraction
    self.set_content_source_for_context(content_list, "minerU")
  
    # 3. Separate text and multimodal content
    text_items = [item for item in content_list if item["type"] == "text"]
    multimodal_items = [item for item in content_list if item["type"] != "text"]
  
    # 4. Process text content (LightRAG)
    text_content = "\n\n".join([item["text"] for item in text_items])
    await self.lightrag.ainsert(text_content)
  
    # 5. Process multimodal content (RAGAnything)
    await self._process_multimodal_content(
        multimodal_items, file_path, doc_id
    )
  
    # 6. Mark processing complete
    await self._mark_multimodal_processing_complete(doc_id)
```

### 10.4 Storage Architecture

```python
# Storage components
1. Text Chunks Database
   - Stores all text chunks
   - Includes multimodal descriptions
   - Key: chunk_id

2. Chunks Vector Database
   - Vector embeddings of chunks
   - Enables similarity search
   - Key: chunk_id

3. Entities Vector Database
   - Vector embeddings of entities
   - Includes multimodal entities
   - Key: entity_id

4. Relationships Vector Database
   - Vector embeddings of relationships
   - Cross-modal connections
   - Key: relation_id

5. Knowledge Graph
   - Graph structure (nodes + edges)
   - Entity relationships
   - Hierarchical structure
```

---

## Summary: Key Capabilities

### ✅ Table Data Handling

- **Detection**: Automatic table boundary detection
- **Extraction**: Cell-level text extraction with structure preservation
- **Analysis**: LLM-powered statistical and trend analysis
- **Context**: Surrounding text integration for better interpretation
- **Storage**: Both visual (image) and structured (markdown) formats

### ✅ Image Data Handling

- **Formats**: PNG, JPG, BMP, TIFF, GIF, WebP (auto-conversion)
- **Analysis**: Vision model (GPT-4o, GPT-4-Vision) for comprehensive description
- **Features**: Object detection, text recognition, chart interpretation
- **Context**: Document context integration for accurate analysis
- **Storage**: Base64 encoding for VLM queries, path references in knowledge graph

### ✅ Layout Detection

- **Structure**: Automatic header, paragraph, list detection
- **Hierarchy**: Multi-level document structure preservation
- **Positioning**: Page-based and chunk-based location tracking
- **Relationships**: Spatial and semantic relationship mapping
- **Format**: Standardized content_list with type annotations

### ✅ Scanned Documents/Images

- **OCR**: Forced OCR mode for scanned content
- **Languages**: Multi-language OCR support (English, Chinese, Japanese, etc.)
- **Quality**: GPU acceleration for faster processing
- **Formats**: PDF, JPG, PNG, and other image formats
- **Integration**: Seamless integration with multimodal processing pipeline

---

## Conclusion

RAG-Anything provides a **complete end-to-end solution** for multimodal document processing:

1. **Powerful Parsing**: MinerU/Docling with advanced layout detection and OCR
2. **Intelligent Analysis**: Vision models for images, LLMs for tables/equations
3. **Context-Aware**: Surrounding content integration for accurate interpretation
4. **Knowledge Graph**: Multimodal entity and relationship storage
5. **Flexible Retrieval**: Hybrid vector-graph search with modality-aware ranking

The system handles **all document types** (digital PDFs, scanned documents, images) and **all content types** (text, images, tables, equations) through a unified, configurable pipeline.



# Models Used in RAG-Anything Pipeline

## 1. Document Parsing (MinerU/Docling)

- **MinerU Built-in Models** - Layout detection, table recognition, formula extraction
- **PaddleOCR** - Text extraction from scanned documents and images
- **LayoutLMv3** - Document layout understanding and structure detection
- **TableTransformer** - Table structure recognition and cell detection

## 2. Image Analysis (Vision Models)

- **GPT-4o** - Comprehensive visual understanding with text and image input
- **GPT-4-Vision** - Advanced image analysis and description generation
- **Claude 3 Opus/Sonnet** - Multimodal vision-language understanding
- **Gemini Pro Vision** - Google's multimodal model for image analysis
- **Qwen-VL** - Open-source vision-language model
- **LLaVA** - Open-source large language and vision assistant

## 3. Table/Equation Analysis (LLMs)

- **GPT-4o-mini** - Fast and cost-effective text analysis
- **GPT-4** - Advanced reasoning for complex tables and equations
- **Claude 3.5 Sonnet** - Excellent structured data interpretation
- **Llama 3.1 70B/405B** - Open-source alternative for analysis
- **Qwen2.5** - Strong performance on mathematical content
- **DeepSeek-V2** - Cost-effective Chinese and English analysis

## 4. Text Embeddings (Vector Search)

- **text-embedding-3-large** - OpenAI's 3072-dim embedding model
- **text-embedding-3-small** - OpenAI's 1536-dim faster alternative
- **voyage-large-2** - High-quality embeddings from Voyage AI
- **bge-large-en-v1.5** - Open-source BAAI embedding model
- **gte-large** - Alibaba's general text embedding model
- **e5-mistral-7b-instruct** - Open-source instruction-tuned embeddings

## 5. Entity Extraction (Knowledge Graph)

- **GPT-4o-mini** - Extract entities and relationships from text chunks
- **GPT-4** - More accurate entity recognition for complex content
- **Claude 3.5 Sonnet** - Strong structured output for entity extraction

## 6. Query Processing (Retrieval)

- **Same LLM as Step 3** - Generate final answers from retrieved context
- **Same Embedding as Step 4** - Query embedding for similarity search

---

## Typical Configuration Example

```python
# Production setup
llm_model = "gpt-4o-mini"           # Text/table/equation analysis
vision_model = "gpt-4o"             # Image analysis
embedding_model = "text-embedding-3-large"  # Vector search

# Budget-friendly setup
llm_model = "llama-3.1-70b"         # Via Groq/Together AI
vision_model = "llava-v1.6-34b"     # Open-source vision model
embedding_model = "bge-large-en-v1.5"  # Local embeddings

# High-accuracy setup
llm_model = "gpt-4"                 # Maximum reasoning capability
vision_model = "gpt-4o"             # Best vision understanding
embedding_model = "voyage-large-2"  # Premium embeddings
```



# Models That Run Locally (On Your Machine)

## 1. Document Parsing - **REQUIRED LOCAL**

### MinerU Built-in Models (Mandatory)

- **LayoutLMv3** - Document layout detection (runs locally via MinerU)
- **TableTransformer** - Table structure recognition (runs locally via MinerU)
- **PaddleOCR** - Text extraction from images/scans (runs locally via MinerU)
- **Formula Detection Models** - Mathematical equation extraction (runs locally via MinerU)

**Note**: These are **automatically downloaded and run locally** when you use MinerU. No API calls.

---

## 2. Optional Local Models (If You Choose)

### Vision Models (For Image Analysis)

- **LLaVA-v1.6-34B** - Open-source vision-language model
- **Qwen-VL-Chat** - Alibaba's multimodal model
- **CogVLM** - Chinese vision-language model
- **MiniCPM-V** - Lightweight multimodal model

### LLMs (For Text/Table/Equation Analysis)

- **Llama 3.1 (8B/70B/405B)** - Meta's open-source LLM
- **Qwen2.5 (7B/14B/72B)** - Alibaba's multilingual LLM
- **DeepSeek-V2** - Chinese open-source LLM
- **Mistral (7B/8x7B/8x22B)** - European open-source LLM

### Embedding Models (For Vector Search)

- **bge-large-en-v1.5** - BAAI's embedding model (1024-dim)
- **gte-large** - Alibaba's embedding model (1024-dim)
- **e5-mistral-7b-instruct** - Instruction-tuned embeddings (4096-dim)
- **nomic-embed-text** - Efficient local embeddings (768-dim)

---

## 3. Hybrid Setup (Recommended)

```python
# MinerU parsing: LOCAL (mandatory)
parser = "mineru"  # Runs locally with downloaded models

# Image analysis: API (easier, better quality)
vision_model = "gpt-4o"  # API-based

# Text/Table analysis: API (easier)
llm_model = "gpt-4o-mini"  # API-based

# Embeddings: LOCAL (cost-effective)
embedding_model = "bge-large-en-v1.5"  # Runs locally
```

---

## Summary

**Must Run Locally:**

- ✅ **MinerU/Docling parsers** - Layout detection, OCR, table extraction (no choice, always local)

**Can Run Locally (Optional):**

- ⚙️ Vision models (LLaVA, Qwen-VL)
- ⚙️ LLMs (Llama, Qwen, Mistral)
- ⚙️ Embedding models (bge, gte, e5)

**Typical Choice:**

- **Parsing**: Local (MinerU - required)
- **Analysis**: API (GPT-4o, GPT-4o-mini - easier)
- **Embeddings**: Local (bge-large - cost-effective)


# MinerU - Document Parsing Engine

## What is MinerU?

**MinerU** is an **open-source document parsing library** developed by OpenDataLab that extracts structured content from PDFs, images, and documents with high fidelity.

## Core Purpose

Converts complex documents → Structured data (text, tables, images, formulas) with layout preservation

## Key Capabilities

### 1. **Layout Detection**

- Identifies headers, paragraphs, lists, sections
- Preserves document hierarchy and structure
- Detects reading order

### 2. **OCR (Optical Character Recognition)**

- Extracts text from scanned PDFs and images
- Multi-language support (English, Chinese, Japanese, etc.)
- Handles handwritten text (limited)

### 3. **Table Extraction**

- Detects table boundaries and structure
- Extracts cell content with row/column relationships
- Outputs as markdown or structured format
- Captures table images

### 4. **Formula Recognition**

- Extracts mathematical equations
- Converts to LaTeX format
- Preserves formula structure

### 5. **Image Extraction**

- Identifies and extracts embedded images
- Saves as separate files
- Captures captions and footnotes

## How RAG-Anything Uses MinerU

```python
# RAG-Anything workflow
Document (PDF/Image) 
    ↓
MinerU Parser (runs locally)
    ↓
content_list.json
[
  {"type": "text", "text": "...", "page_idx": 0},
  {"type": "image", "img_path": "...", "page_idx": 1},
  {"type": "table", "table_body": "...", "page_idx": 2}
]
    ↓
RAG-Anything processes each item
```

## Technical Details

- **Repository**: https://github.com/opendatalab/MinerU
- **Runs**: Locally on your machine (CPU/GPU)
- **Models**: Downloads AI models automatically on first use
- **Output**: JSON content list + Markdown + extracted images
- **GPU Support**: CUDA acceleration for faster processing

## Installation

```bash
# Installed automatically with RAG-Anything
pip install raganything

# Verify MinerU
mineru --version
```

## Parse Methods

```python
# Auto mode - smart detection
parse_method="auto"  # MinerU decides best approach

# OCR mode - force OCR for scanned docs
parse_method="ocr"   # Uses PaddleOCR

# Text mode - extract embedded text only
parse_method="txt"   # Faster, no OCR
```

## Summary

**MinerU = The document parser that runs locally and converts your PDFs/images into structured data that RAG-Anything can process.**

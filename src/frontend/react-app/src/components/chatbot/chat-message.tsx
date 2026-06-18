import {
  Box,
  Spinner,
  Tabs,
  Textarea,
  TextContent,
} from "@cloudscape-design/components";
import { useCallback, useContext, useEffect, useState } from "react";
import { JsonView, darkStyles, collapseAllNested } from "react-json-view-lite";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import styles from "../../styles/chat.module.scss";
import {
  ChatBotConfiguration,
  ChatBotHistoryItem,
  ChatBotMessageType,
  ChatBotToken,
  SessionFile,
  RagDocument,
  ChabotInputModality,
} from "./types";

import "react-json-view-lite/dist/index.css";
import "../../styles/app.scss";
import { BaseChatMessage } from "./BaseChatMessage";
import { CopyWithPopoverButton } from "./CopyButton";
import { AppContext } from "../../common/app-context";
import { ApiClient } from "../../common/api-client/api-client";
import { ChatMessageMediaDisplay } from "./chat-message-media-display";
import { ThinkingSteps } from "./thinking-steps";
import { AgentToolSteps } from "./agent-tool-steps";

export interface ChatMessageProps {
  message: ChatBotHistoryItem;
  configuration?: ChatBotConfiguration;
  showMetadata?: boolean;
  onThumbsUp: () => void;
  onThumbsDown: () => void;
}

function hasMediaFiles(
  images: SessionFile[],
  videos: SessionFile[],
  documents: SessionFile[]
): boolean {
  return [images, documents, videos].some(
    (mediaArray) => mediaArray?.length > 0
  );
}

function PromptTabs(props: { prompts: string[] | string[][] }) {
  const [promptIndex, setPromptIndex] = useState("0");
  let promptList: string[] = [];
  if (props.prompts[0][0].length > 1) {
    promptList = (props.prompts as string[][]).map((p) => p[0]);
  } else {
    promptList = props.prompts as string[];
  }
  return (
    <>
      <div className={styles.btn_chabot_metadata_copy}>
        <CopyWithPopoverButton
          onCopy={() => {
            navigator.clipboard.writeText(promptList[parseInt(promptIndex)]);
          }}
        />
      </div>
      <Tabs
        tabs={promptList.map((p, i) => {
          return {
            id: `${i}`,
            label: `Prompt ${promptList.length > 1 ? i + 1 : ""}`,
            content: <Textarea value={p} readOnly={true} rows={8} />,
          };
        })}
        activeTabId={promptIndex}
        onChange={({ detail }) => setPromptIndex(detail.activeTabId)}
      />
    </>
  );
}

// Presigned URL 캐시 (컴포넌트 외부에서 관리)
const presignedUrlCache = new Map<string, { url: string; timestamp: number }>();
const CACHE_TTL = 50 * 60 * 1000; // 50분 (presigned URL은 보통 1시간 유효)

// S3 이미지 URL을 처리하는 컴포넌트
function S3ImageRenderer({ src, alt }: { src?: string; alt?: string }) {
  const appContext = useContext(AppContext);
  const [imageUrl, setImageUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    // 상태 초기화
    setError(null);
    setLoading(true);
    setImageUrl(null);

    // S3 URL인지 확인 (s3://bucket/key 형식)
    if (!src || !src.startsWith("s3://")) {
      setImageUrl(src || null);
      setLoading(false);
      return;
    }

    // 컴포넌트 언마운트 추적
    let isMounted = true;
    const abortController = new AbortController();

    // 캐시에서 유효한 URL 확인
    const cachedEntry = presignedUrlCache.get(src);
    const now = Date.now();

    if (cachedEntry && (now - cachedEntry.timestamp) < CACHE_TTL) {
      console.log("S3ImageRenderer: Using cached URL for", src);
      if (isMounted) {
        setImageUrl(cachedEntry.url);
        setLoading(false);
      }
      return;
    }

    // S3 URL을 presigned URL로 변환 (재시도 로직 포함)
    const fetchPresignedUrl = async (retryCount = 0) => {
      const MAX_RETRIES = 2;
      const RETRY_DELAY = 1000; // 1초

      if (!appContext) {
        const errorMsg = "AppContext is not available";
        console.error("S3ImageRenderer Error:", errorMsg);
        if (isMounted) {
          setError(errorMsg);
          setLoading(false);
        }
        return;
      }

      try {
        const apiClient = new ApiClient(appContext);
        const result = await apiClient.documents.getPresignedImageUrl(src);

        // 언마운트된 경우 상태 업데이트 중단
        if (!isMounted || abortController.signal.aborted) {
          console.log("S3ImageRenderer: Component unmounted, aborting");
          return;
        }

        if (result.data?.getPresignedImageUrl) {
          const presignedUrl = result.data.getPresignedImageUrl;

          // URL 진단 로그
          console.log("S3ImageRenderer - Presigned URL received:", {
            s3Uri: src,
            presignedUrl: presignedUrl,
            urlLength: presignedUrl.length,
            hasPlus: presignedUrl.includes('+'),
            hasSpace: presignedUrl.includes(' '),
            hasPercent: presignedUrl.includes('%'),
          });

          // 캐시에 저장
          presignedUrlCache.set(src, {
            url: presignedUrl,
            timestamp: Date.now()
          });

          setImageUrl(presignedUrl);
          setError(null);
        } else {
          const errorMsg = `Failed to get presigned URL: ${JSON.stringify(result)}`;
          console.error("S3ImageRenderer Error:", errorMsg);

          // 재시도 로직
          if (retryCount < MAX_RETRIES) {
            console.log(`Retrying (${retryCount + 1}/${MAX_RETRIES}) for:`, src);
            setTimeout(() => {
              if (isMounted && !abortController.signal.aborted) {
                fetchPresignedUrl(retryCount + 1);
              }
            }, RETRY_DELAY * (retryCount + 1)); // 지수 백오프
            return;
          }

          setError(errorMsg);
        }
      } catch (err) {
        // 언마운트나 abort된 경우 에러 무시
        if (!isMounted || abortController.signal.aborted) {
          console.log("S3ImageRenderer: Request aborted or component unmounted");
          return;
        }

        const errorMsg = `Error fetching presigned URL: ${err instanceof Error ? err.message : String(err)}`;
        console.error("S3ImageRenderer Error:", errorMsg, err);

        // 재시도 로직
        if (retryCount < MAX_RETRIES) {
          console.log(`Retrying after error (${retryCount + 1}/${MAX_RETRIES}) for:`, src);
          setTimeout(() => {
            if (isMounted && !abortController.signal.aborted) {
              fetchPresignedUrl(retryCount + 1);
            }
          }, RETRY_DELAY * (retryCount + 1));
          return;
        }

        setError(errorMsg);
      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    };

    fetchPresignedUrl();

    // Cleanup: 컴포넌트 언마운트 시 진행 중인 요청 취소
    return () => {
      isMounted = false;
      abortController.abort();
    };
  }, [src]); // appContext 의존성 제거 (안정화)

  if (loading) {
    return (
      <span style={{ display: "inline-block", textAlign: "center", padding: "8px" }}>
        <Spinner size="normal" />
      </span>
    );
  }

  if (error || !imageUrl) {
    // 콘솔에 상세 에러 정보 출력
    if (error) {
      console.error("S3ImageRenderer - Image display failed:", {
        src: src,
        error: error,
        timestamp: new Date().toISOString()
      });
    }

    return (
      <span style={{ display: "inline-block", padding: "8px" }}>
        <small style={{ color: "#d13212" }}>
          ⚠️ 이미지를 표시할 수 없습니다: {src}
          {error && (
            <div style={{ marginTop: "4px", fontSize: "0.85em", color: "#666" }}>
              {error}
            </div>
          )}
        </small>
      </span>
    );
  }

  return (
    <img
      src={imageUrl}
      alt={alt || "Image from document"}
      style={{
        maxWidth: "100%",
        height: "auto",
        display: "block",
        marginTop: "8px",
        marginBottom: "8px",
      }}
      onLoad={(e) => {
        const target = e.target as HTMLImageElement;
        console.log("S3ImageRenderer - Image loaded successfully:", {
          src: src,
          originalUrl: imageUrl,
          actualSrc: target.src,
          urlsMatch: imageUrl === target.src,
          timestamp: new Date().toISOString()
        });
      }}
      onError={(e) => {
        const target = e.target as HTMLImageElement;
        const errorMsg = `Image failed to load from presigned URL`;

        console.error("S3ImageRenderer - Image onError:", {
          s3Uri: src,
          setImageUrl: imageUrl,
          actualImgSrc: target.src,
          urlsMatch: imageUrl === target.src,
          urlModified: imageUrl !== target.src,
          naturalWidth: target.naturalWidth,
          naturalHeight: target.naturalHeight,
          error: e,
          timestamp: new Date().toISOString()
        });

        // URL이 변경되었는지 확인
        if (imageUrl !== target.src) {
          console.error("⚠️ URL이 변경됨! React가 설정한 URL과 실제 img.src가 다릅니다:", {
            expected: imageUrl,
            actual: target.src,
            diff: {
              expectedLength: imageUrl.length,
              actualLength: target.src.length,
            }
          });
        }

        // Presigned URL을 직접 테스트하여 HTTP 상태 확인
        fetch(imageUrl, { method: 'HEAD' })
          .then(response => {
            console.error("S3ImageRenderer - HEAD request result:", {
              status: response.status,
              statusText: response.statusText,
              ok: response.ok,
              headers: {
                'content-type': response.headers.get('content-type'),
                'content-length': response.headers.get('content-length'),
                'access-control-allow-origin': response.headers.get('access-control-allow-origin'),
              },
              url: imageUrl
            });

            if (!response.ok) {
              console.error(`HTTP ${response.status}: ${response.statusText}`);
            }

            if (!response.headers.get('access-control-allow-origin')) {
              console.error("⚠️ CORS 문제 의심: 'access-control-allow-origin' 헤더가 없습니다.");
            }
          })
          .catch(fetchError => {
            console.error("S3ImageRenderer - HEAD request failed:", {
              error: fetchError,
              message: fetchError instanceof Error ? fetchError.message : String(fetchError)
            });
          });

        setError(errorMsg);
      }}
    />
  );
}

function RagDocumentMultimodalContent({ doc }: { doc: RagDocument }) {
  const contentType = doc.metadata.content_type;
  const multimodal = doc.metadata.multimodal_data;
  const [imageError, setImageError] = useState(false);
  const [imageLoaded, setImageLoaded] = useState(false);

  if (!multimodal || !contentType) return null;

  // Check if a real base64 value is present (not "<omitted>" placeholder)
  const hasBase64 =
    multimodal.image_base64 &&
    multimodal.image_base64 !== "<omitted>" &&
    multimodal.image_base64.length > 100;

  if (contentType === "image") {
    // Render priority: image_base64 → img_s3_uri (presigned URL) → warning
    const imageDataUrl = hasBase64
      ? `data:image/jpeg;base64,${multimodal.image_base64}`
      : null;
    const s3Uri = multimodal.img_s3_uri || null;

    if (!imageDataUrl && !s3Uri) {
      // Neither source available
      return (
        <Box margin={{ bottom: "s" }}>
          <Box padding="s" variant="div">
            <TextContent>
              <small style={{ color: "#d13212" }}>
                ⚠️ 이미지를 표시할 수 없습니다.
              </small>
            </TextContent>
          </Box>
          {multimodal.summary && (
            <TextContent>
              <small style={{ color: "#666" }}>
                <strong>Summary:</strong> {multimodal.summary}
              </small>
            </TextContent>
          )}
        </Box>
      );
    }

    return (
      <Box margin={{ bottom: "s" }}>
        {!imageError ? (
          imageDataUrl ? (
            <img
              src={imageDataUrl}
              alt={multimodal.summary || "Image from document"}
              style={{
                maxWidth: "100%",
                height: "auto",
                display: "block",
                visibility: imageLoaded ? "visible" : "hidden",
                position: imageLoaded ? "relative" : "absolute",
              }}
              onLoad={() => setImageLoaded(true)}
              onError={() => {
                console.error("Failed to load image from base64");
                setImageError(true);
              }}
            />
          ) : (
            <S3ImageRenderer
              src={s3Uri!}
              alt={multimodal.summary || "Image from document"}
            />
          )
        ) : (
          // base64 failed → try S3 fallback, or show warning
          s3Uri ? (
            <S3ImageRenderer
              src={s3Uri}
              alt={multimodal.summary || "Image from document"}
            />
          ) : (
            <Box padding="s" variant="div">
              <TextContent>
                <small style={{ color: "#d13212" }}>
                  ⚠️ 이미지를 표시할 수 없습니다.
                </small>
              </TextContent>
            </Box>
          )
        )}
        {!imageLoaded && !imageError && imageDataUrl && (
          <Box textAlign="center" padding="s">
            <Spinner size="normal" />
          </Box>
        )}
        {multimodal.summary && (
          <TextContent>
            <small style={{ color: "#666" }}>
              <strong>Summary:</strong> {multimodal.summary}
            </small>
          </TextContent>
        )}
      </Box>
    );
  }

  if (contentType === "table" && multimodal.table_body) {
    return (
      <Box margin={{ bottom: "s" }}>
        <div
          style={{ overflowX: "auto", maxWidth: "100%" }}
          className={styles.markdownTable}
          dangerouslySetInnerHTML={{ __html: multimodal.table_body }}
        />
        {multimodal.summary && (
          <TextContent>
            <small style={{ color: "#666" }}>
              <strong>Summary:</strong> {multimodal.summary}
            </small>
          </TextContent>
        )}
      </Box>
    );
  }

  return null;
}

export default function ChatMessage(props: ChatMessageProps) {
  const appContext = useContext(AppContext);
  const [loading, setLoading] = useState<boolean>(false);
  const [message, setMessage] = useState<ChatBotHistoryItem>(props.message);
  const [documents, setDocuments] = useState<SessionFile[]>(
    [] as SessionFile[]
  );
  const [images, setImages] = useState<SessionFile[]>([] as SessionFile[]);
  const [videos, setVideos] = useState<SessionFile[]>([] as SessionFile[]);
  const [documentIndex, setDocumentIndex] = useState("0");
  const tokenAnimation = appContext?.config.token_animation ?? "none";
  const [processingAsyncFiles, setProcessingAsyncFiles] =
    useState<boolean>(false);
  const [asyncFiles, setAsyncFiles] = useState<SessionFile[]>([]);
  const [processedKeys, setProcessedKeys] = useState<Set<string>>(new Set());

  useEffect(() => {
    setMessage(props.message);
  }, [props.message]);

  const isAIResponseLoading = useCallback(() => {
    if (message.type !== ChatBotMessageType.AI) {
      return false;
    }
    const { images, videos, documents } = props.message.metadata as Record<
      string,
      SessionFile[]
    >;
    const hasAttachments = hasMediaFiles(images, videos, documents);
    return hasAttachments ? loading : props.message.content?.length === 0;
  }, [props.message.metadata, props.message.content, loading]); // eslint-disable-line react-hooks/exhaustive-deps

  const getSignedUrl = useCallback(
    async (apiClient: ApiClient, file: SessionFile): Promise<string | null> => {
      // file.key가 없는 경우 early return
      if (!file.key) {
        console.warn(`File key is undefined for file:`, file);
        return null;
      }

      try {
        const response = await apiClient.sessions.getFileSignedUrl(file.key);
        console.log(`File ${file.key} retrieved: ${response.data?.getFileURL}`);
        return response.data?.getFileURL || null;
      } catch (error) {
        console.log(
          `File ${file.key} could not be retrieved ${JSON.stringify(error)}`
        );
        return null;
      }
    },
    []
  );

  const processPendingFiles = useCallback(
    async (apiClient: ApiClient, pendingFiles: SessionFile[]) => {
      const retryDelay = 30000;
      const maxRetries = 12;
      let retryCount = 0;
      let remainingFiles = pendingFiles.filter(
        (file) => !processedKeys.has(file.key)
      );

      if (remainingFiles.length === 0) return;

      setProcessingAsyncFiles(true);
      setAsyncFiles(remainingFiles);

      try {
        while (remainingFiles.length > 0 && retryCount < maxRetries) {
          const stillPending: SessionFile[] = [];
          const newlyReady: SessionFile[] = [];

          await Promise.all(
            remainingFiles.map(async (file) => {
              if (processedKeys.has(file.key)) return;

              const signedUrl = await getSignedUrl(apiClient, file);
              if (signedUrl) {
                newlyReady.push({ ...file, url: signedUrl });
                setProcessedKeys((prev) => new Set([...prev, file.key]));
              } else {
                stillPending.push(file);
              }
            })
          );

          if (newlyReady.length > 0) {
            setVideos((prev) => {
              const existingKeys = new Set(prev.map((f) => f.key));
              const uniqueNewFiles = newlyReady.filter(
                (f) =>
                  !existingKeys.has(f.key) &&
                  f.type === ChabotInputModality.Video
              );
              return [...prev, ...uniqueNewFiles];
            });
          }

          remainingFiles = stillPending;
          setAsyncFiles(remainingFiles);

          if (remainingFiles.length > 0) {
            await new Promise((resolve) => setTimeout(resolve, retryDelay));
            retryCount++;
          }
        }
      } finally {
        setProcessingAsyncFiles(false);
        setAsyncFiles([]);
      }

      if (remainingFiles.length > 0) {
        console.warn("Some files could not be processed:", remainingFiles);
      }
    },
    [getSignedUrl, processedKeys]
  );

  useEffect(() => {
    const processFiles = async () => {
      const sessionFiles: SessionFile[] = [
        ...((message.metadata.images || []) as SessionFile[]),
        ...((message.metadata.videos || []) as SessionFile[]),
        ...((message.metadata.documents || []) as SessionFile[]),
      ].filter((file) => file && file.key); // file.key가 있는 SessionFile만 처리

      if (!appContext || sessionFiles.length === 0) return;

      const apiClient = new ApiClient(appContext);
      setLoading(true);

      try {
        const pendingFiles: SessionFile[] = [];
        const immediateFiles: SessionFile[] = [];
        await Promise.all(
          (sessionFiles as SessionFile[]).map(async (file: SessionFile) => {
            if (processedKeys.has(file.key)) return;

            const signedUrl = await getSignedUrl(apiClient, file);
            if (signedUrl) {
              immediateFiles.push({ ...file, url: signedUrl });
              setProcessedKeys((prev) => new Set([...prev, file.key]));
            } else if (file.type === ChabotInputModality.Video) {
              // Video files to be processed asynchronously
              pendingFiles.push(file);
            }
          })
        );

        setImages((prev: SessionFile[]) => {
          const existingKeys = new Set(prev.map((f) => f.key));
          const uniqueImages = immediateFiles.filter(
            (f) =>
              f.type === ChabotInputModality.Image && !existingKeys.has(f.key)
          );
          return [...prev, ...uniqueImages];
        });

        setDocuments((prev: SessionFile[]) => {
          const existingKeys = new Set(prev.map((f) => f.key));
          const uniqueDocuments = immediateFiles.filter(
            (f) =>
              f.type === ChabotInputModality.Document &&
              !existingKeys.has(f.key)
          );
          return [...prev, ...uniqueDocuments];
        });

        setVideos((prev: SessionFile[]) => {
          const existingKeys = new Set(prev.map((f) => f.key));
          const uniqueVideos = immediateFiles.filter(
            (f) =>
              f.type === ChabotInputModality.Video && !existingKeys.has(f.key)
          );
          return [...prev, ...uniqueVideos];
        });

        if (pendingFiles.length > 0) {
          processPendingFiles(apiClient, pendingFiles);
        }
      } catch (error) {
        console.error("Error processing files:", error);
      } finally {
        setLoading(false);
      }
    };
    processFiles();
  }, [
    appContext,
    message,
    props.message.metadata,
    processPendingFiles,
    getSignedUrl,
    processedKeys,
  ]);

  let content = "";
  const isStreaming =
    !props.message.isFinalized &&
    props.message.tokens &&
    props.message.tokens.length > 0;
  // Collect sequential tokens for streaming display
  const sequentialTokens: ChatBotToken[] = [];
  if (props.message.tokens && props.message.tokens.length > 0) {
    // Build content from sequential tokens
    // If I have 1,2,4, it would only display 1,2.
    let currentSequence: number | undefined = undefined;
    for (const token of props.message.tokens) {
      if (
        currentSequence === undefined ||
        currentSequence + 1 == token.sequenceNumber
      ) {
        currentSequence = token.sequenceNumber;
        content += token.value;
        sequentialTokens.push(token);
      }
    }
  }
  if (props.message.content && props.message.content.length > 0 && !isStreaming) {
    // Use finalized content
    content = props.message.content;
  }

  return (
    <div style={{ marginTop: message.type == "ai" ? "0" : "0.5em" }}>
      <BaseChatMessage
        data-locator="chatbot-ai-container"
        role={props.message?.type === ChatBotMessageType.AI ? "ai" : "human"}
        onCopy={() => {
          navigator.clipboard.writeText(props.message.content);
        }}
        waiting={isAIResponseLoading()}
        onFeedback={(thumb) => {
          // eslint-disable-next-line @typescript-eslint/no-unused-expressions
          thumb && thumb === "up" ? props.onThumbsUp() : props.onThumbsDown();
        }}
        name={
          props.message?.type === ChatBotMessageType.Human ? "" : "Assistant"
        }
        expandableContent={
          props.message.type == ChatBotMessageType.AI &&
          ((props?.showMetadata && props.message.metadata) ||
            (props.message.metadata && props.configuration?.showMetadata)) ? (
            <>
              <JsonView
                shouldExpandNode={collapseAllNested}
                data={JSON.parse(
                  JSON.stringify(props.message.metadata).replace(
                    /\\n/g,
                    "\\\\n"
                  )
                )}
                style={{
                  ...darkStyles,
                  stringValue: "jsonStrings",
                  numberValue: "jsonNumbers",
                  booleanValue: "jsonBool",
                  nullValue: "jsonNull",
                  container: "jsonContainer",
                }}
              />
              {props.message.metadata.documents &&
                (props.message.metadata.documents as RagDocument[]).length >
                0 && (
                  <>
                    <div className={styles.btn_chabot_metadata_copy}>
                      <CopyWithPopoverButton
                        onCopy={() => {
                          navigator.clipboard.writeText(
                            (props.message.metadata.documents as RagDocument[])[
                              parseInt(documentIndex)
                              ].page_content
                          );
                        }}
                      />
                    </div>
                    <Tabs
                      tabs={(
                        props.message.metadata.documents as RagDocument[]
                      ).map((p: RagDocument, i) => {
                        // Base label: filename, title, or document ID
                        const baseLabel =
                          p.metadata.path?.split("/").at(-1) ??
                          p.metadata.title ??
                          p.metadata.document_id.slice(-8);

                        // Add page number information if available (convert from 0-based to 1-based)
                        let pageInfo = "";

                        // Helper function to safely parse page number
                        const parsePageNum = (val: any): number | null => {
                          if (val === null || val === undefined) return null;
                          const num = typeof val === 'number' ? val : parseInt(String(val), 10);
                          return !isNaN(num) && num >= 0 ? num : null;
                        };

                        const pageStart = parsePageNum(p.metadata.page_start);
                        const pageEnd = parsePageNum(p.metadata.page_end);
                        const pageIdx = parsePageNum(p.metadata.page_idx);

                        if (pageStart !== null && pageEnd !== null) {
                          // Multi-page chunk (text chunks)
                          const startPage = pageStart + 1;
                          const endPage = pageEnd + 1;
                          if (startPage === endPage) {
                            pageInfo = `, p${startPage}`;
                          } else {
                            pageInfo = `, p${startPage} - p${endPage}`;
                          }
                        } else if (pageIdx !== null) {
                          // Single-page chunk (image/table chunks)
                          pageInfo = `, p${pageIdx + 1}`;
                        }
                        console.log(`Document ${i} - baseLabel: ${baseLabel}, pageInfo: ${pageInfo}`);
                        return {
                          id: `${i}`,
                          label: baseLabel + pageInfo,
                          content: (
                            <>
                              <RagDocumentMultimodalContent doc={p} />
                              <Box padding={{ top: "s" }}>
                                <div className={styles.markdownBody}>
                                  <ReactMarkdown
                                    remarkPlugins={[remarkGfm]}
                                    urlTransform={(url) => {
                                      console.log('urlTransform called with:', url);
                                      // s3:// URL을 그대로 반환 (ReactMarkdown이 필터링하지 않도록)
                                      return url;
                                    }}
                                    components={{
                                      // S3 이미지를 커스텀 렌더러로 처리
                                      img: ({ node, ...props }) => {
                                        // 디버깅: ReactMarkdown이 전달하는 props 확인
                                        console.log('ReactMarkdown img element - props:', props);
                                        console.log('  - src:', props.src);
                                        console.log('  - alt:', props.alt);
                                        return (
                                          <S3ImageRenderer
                                            src={props.src}
                                            alt={props.alt}
                                          />
                                        );
                                      },
                                      // 코드 블록 스타일
                                      code: ({ node, className, children, ...props }) => {
                                        // inline code는 className이 없음
                                        const isInline = !className;
                                        return isInline ? (
                                          <code
                                            style={{
                                              backgroundColor: "#f4f4f4",
                                              padding: "2px 4px",
                                              borderRadius: "3px",
                                            }}
                                            {...props}
                                          >
                                            {children}
                                          </code>
                                        ) : (
                                          <code
                                            className={className}
                                            style={{
                                              display: "block",
                                              backgroundColor: "#f4f4f4",
                                              padding: "8px",
                                              borderRadius: "3px",
                                              overflowX: "auto",
                                            }}
                                            {...props}
                                          >
                                            {children}
                                          </code>
                                        );
                                      },
                                    }}
                                  >
                                    {(() => {
                                      // 디버깅: page_content 내용 확인
                                      console.log('=== RAG Document Content ===');
                                      console.log('Full page_content:', p.page_content);
                                      console.log('Contains ![](s3://):', p.page_content.includes('![](s3://'));
                                      console.log('First 500 chars:', p.page_content.substring(0, 500));
                                      return p.page_content;
                                    })()}
                                  </ReactMarkdown>
                                </div>
                              </Box>
                            </>
                          ),
                        };
                      })}
                      activeTabId={documentIndex}
                      onChange={({ detail }) =>
                        setDocumentIndex(detail.activeTabId)
                      }
                    />
                  </>
                )}
              {props.message.metadata.prompts &&
                (props.message.metadata.prompts as string[]).length > 0 && (
                  <PromptTabs
                    prompts={props.message.metadata.prompts as string[]}
                  />
                )}
            </>
          ) : undefined
        }
      >
        <>
          {!loading && hasMediaFiles(images, documents, videos) && (
            <ChatMessageMediaDisplay
              images={images}
              documents={documents}
              videos={videos}
              isAIMessage={
                props.message?.type === ChatBotMessageType.AI
              }
            />
          )}
          {props.message?.type === ChatBotMessageType.AI &&
            props.message.thinkingSteps &&
            props.message.thinkingSteps.length > 0 && (
              <ThinkingSteps
                steps={props.message.thinkingSteps}
                isThinking={
                  !props.message.isFinalized &&
                  props.message.thinkingSteps.length > 0
                }
              />
            )
          }
          {props.message?.type === ChatBotMessageType.AI &&
            props.message.toolUseSteps &&
            props.message.toolUseSteps.length > 0 && (
              <AgentToolSteps steps={props.message.toolUseSteps} isFinalized={props.message.isFinalized} />
            )
          }
          {isStreaming && tokenAnimation === "fade-in" ? (
            <div className={styles.streamingContent}>
              {sequentialTokens.map((token) => (
                <span
                  key={token.sequenceNumber}
                  className={styles.tokenNew}
                >
                  {token.value}
                </span>
              ))}
            </div>
          ) : (
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              components={{
                pre(props) {
                  const { children, ...rest } = props;
                  return (
                    <pre {...rest} className={styles.codeMarkdown}>
                      {children}
                    </pre>
                  );
                },
                table(props) {
                  const { children, ...rest } = props;
                  return (
                    <table {...rest} className={styles.markdownTable}>
                      {children}
                    </table>
                  );
                },
                th(props) {
                  const { children, ...rest } = props;
                  return (
                    <th {...rest} className={styles.markdownTableCell}>
                      {children}
                    </th>
                  );
                },
                td(props) {
                  const { children, ...rest } = props;
                  return (
                    <td {...rest} className={styles.markdownTableCell}>
                      {children}
                    </td>
                  );
                },
              }}
            >
              {content?.trim()}
            </ReactMarkdown>
          )}
          {processingAsyncFiles && (
            <Box>
              <TextContent>
                <small>
                  {asyncFiles.map((file) => file.type).join(" and ")}{" "}
                  {asyncFiles.length > 1 ? "are" : "is"} being generated. This
                  might take few minutes. You can keep using the app and come
                  back later.
                </small>
              </TextContent>
              <Spinner />
            </Box>
          )}
        </>
      </BaseChatMessage>
    </div>
  );
}

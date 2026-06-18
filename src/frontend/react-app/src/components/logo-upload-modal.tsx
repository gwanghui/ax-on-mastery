import { useEffect, useRef, useState, useCallback } from "react";
import {
  Modal,
  Box,
  SpaceBetween,
  Button,
  Alert,
  Spinner,
  Grid,
} from "@cloudscape-design/components";
import { generateClient } from "aws-amplify/api";
import * as mutations from "../graphql/mutations";

const client = generateClient();

export interface LogoUploadModalProps {
  visible: boolean;
  onDismiss: () => void;
  onSuccess: () => void;
}

/** 파일을 Base64 문자열로 변환 */
const fileToBase64 = (file: File): Promise<string> => {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = reader.result as string;
      // data:image/png;base64,... 형식에서 순수 Base64 데이터만 추출
      const base64 = result.split(",")[1];
      resolve(base64);
    };
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
};

/** 파일 유효성 검증 */
const validateFile = (file: File): string | null => {
  const maxSize = 2 * 1024 * 1024; // 2MB
  const allowedTypes = [
    "image/png",
    "image/jpeg",
    "image/jpg",
    "image/svg+xml",
  ];
  if (file.size > maxSize) return "파일 크기는 2MB 이하여야 합니다";
  if (!allowedTypes.includes(file.type))
    return "PNG, JPG, JPEG, SVG 파일만 업로드 가능합니다";
  return null;
};

const DEFAULT_LOGO = "/images/default-logo.png";

export default function LogoUploadModal({
  visible,
  onDismiss,
  onSuccess,
}: LogoUploadModalProps) {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [currentLogoUrl, setCurrentLogoUrl] = useState(DEFAULT_LOGO);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // 모달이 열릴 때 현재 적용된 로고 감지
  useEffect(() => {
    if (!visible) return;
    const customLogoUrl = `/branding/custom-logo.png?t=${Date.now()}`;
    const img = new Image();
    img.onload = () => setCurrentLogoUrl(customLogoUrl);
    img.onerror = () => setCurrentLogoUrl(DEFAULT_LOGO);
    img.src = customLogoUrl;
  }, [visible]);

  /** 파일 선택 후 미리보기 생성 */
  const handleFileSelected = useCallback((file: File) => {
    const validationError = validateFile(file);
    if (validationError) {
      setError(validationError);
      return;
    }

    setError(null);
    setSelectedFile(file);

    // FileReader로 미리보기 URL 생성
    const reader = new FileReader();
    reader.onload = () => {
      setPreviewUrl(reader.result as string);
    };
    reader.readAsDataURL(file);
  }, []);

  /** 파일 입력 변경 핸들러 */
  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      handleFileSelected(file);
    }
  };

  /** 드래그 앤 드롭 핸들러 */
  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    const file = e.dataTransfer.files?.[0];
    if (file) {
      handleFileSelected(file);
    }
  };

  /** 클립보드 붙여넣기 핸들러 (Ctrl+V) */
  useEffect(() => {
    if (!visible) return;

    const handlePaste = (e: ClipboardEvent) => {
      const items = e.clipboardData?.items;
      if (!items) return;

      for (let i = 0; i < items.length; i++) {
        if (items[i].type.startsWith("image/")) {
          const file = items[i].getAsFile();
          if (file) {
            handleFileSelected(file);
            break;
          }
        }
      }
    };

    document.addEventListener("paste", handlePaste);
    return () => {
      document.removeEventListener("paste", handlePaste);
    };
  }, [visible, handleFileSelected]);

  /** 모달이 닫힐 때 상태 초기화 */
  useEffect(() => {
    if (!visible) {
      setSelectedFile(null);
      setPreviewUrl(null);
      setUploading(false);
      setError(null);
    }
  }, [visible]);

  /** 업로드 실행 */
  const handleUpload = async () => {
    if (!selectedFile) return;
    setUploading(true);
    setError(null);

    try {
      const base64 = await fileToBase64(selectedFile);
      const result = await client.graphql({
        query: mutations.uploadCustomLogo,
        variables: {
          input: {
            base64Data: base64,
            filename: selectedFile.name,
            contentType: selectedFile.type,
          },
        },
      });

      if (result.data.uploadCustomLogo.success) {
        onSuccess();
      } else {
        setError(
          result.data.uploadCustomLogo.message || "업로드에 실패했습니다"
        );
      }
    } catch (err) {
      console.error("Upload error:", err);
      setError("업로드 중 오류가 발생했습니다");
    } finally {
      setUploading(false);
    }
  };

  /** 기본 로고로 복원 */
  const handleRestoreDefault = async () => {
    setUploading(true);
    setError(null);

    try {
      // 기본 로고 이미지를 fetch하여 Base64로 변환
      const response = await fetch(DEFAULT_LOGO);
      const blob = await response.blob();
      const base64 = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve((reader.result as string).split(",")[1]);
        reader.onerror = reject;
        reader.readAsDataURL(blob);
      });

      const result = await client.graphql({
        query: mutations.uploadCustomLogo,
        variables: {
          input: {
            base64Data: base64,
            filename: "default-logo.png",
            contentType: "image/png",
          },
        },
      });

      if (result.data.uploadCustomLogo.success) {
        onSuccess();
      } else {
        setError(result.data.uploadCustomLogo.message || "복원에 실패했습니다");
      }
    } catch (err) {
      console.error("Restore default error:", err);
      setError("기본 로고 복원 중 오류가 발생했습니다");
    } finally {
      setUploading(false);
    }
  };

  /** 드롭 영역 클릭 시 파일 선택 대화상자 열기 */
  const openFilePicker = () => {
    fileInputRef.current?.click();
  };

  return (
    <Modal
      visible={visible}
      onDismiss={onDismiss}
      header="로고 이미지 변경"
      footer={
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <Button
            variant="normal"
            onClick={handleRestoreDefault}
            disabled={uploading || currentLogoUrl === DEFAULT_LOGO}
          >
            기본값 복원
          </Button>
          <SpaceBetween direction="horizontal" size="xs">
            <Button variant="link" onClick={onDismiss} disabled={uploading}>
              취소
            </Button>
            <Button
              variant="primary"
              onClick={handleUpload}
              disabled={!selectedFile || uploading}
              loading={uploading}
            >
              적용
            </Button>
          </SpaceBetween>
        </div>
      }
    >
      <SpaceBetween size="l">
        {/* Before/After 미리보기 그리드 */}
        <Grid gridDefinition={[{ colspan: 6 }, { colspan: 6 }]}>
          {/* 현재 로고 */}
          <div>
            <Box variant="h4" margin={{ bottom: "xs" }}>
              현재 로고
            </Box>
            <div
              style={{
                border: "1px solid #545b64",
                borderRadius: "8px",
                padding: "16px",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                minHeight: "80px",
                backgroundImage:
                  "linear-gradient(45deg, #808080 25%, transparent 25%), " +
                  "linear-gradient(-45deg, #808080 25%, transparent 25%), " +
                  "linear-gradient(45deg, transparent 75%, #808080 75%), " +
                  "linear-gradient(-45deg, transparent 75%, #808080 75%)",
                backgroundSize: "16px 16px",
                backgroundPosition: "0 0, 0 8px, 8px -8px, -8px 0px",
                backgroundColor: "#999999",
              }}
            >
              <img
                src={currentLogoUrl}
                alt="현재 로고"
                style={{ maxWidth: "100%", maxHeight: "60px" }}
              />
            </div>
          </div>

          {/* 새 로고 미리보기 */}
          <div>
            <Box variant="h4" margin={{ bottom: "xs" }}>
              새 로고
            </Box>
            <div
              style={{
                border: "1px solid #545b64",
                borderRadius: "8px",
                padding: "16px",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                minHeight: "80px",
                backgroundImage:
                  "linear-gradient(45deg, #808080 25%, transparent 25%), " +
                  "linear-gradient(-45deg, #808080 25%, transparent 25%), " +
                  "linear-gradient(45deg, transparent 75%, #808080 75%), " +
                  "linear-gradient(-45deg, transparent 75%, #808080 75%)",
                backgroundSize: "16px 16px",
                backgroundPosition: "0 0, 0 8px, 8px -8px, -8px 0px",
                backgroundColor: "#999999",
              }}
            >
              {previewUrl ? (
                <img
                  src={previewUrl}
                  alt="새 로고 미리보기"
                  style={{ maxWidth: "100%", maxHeight: "60px" }}
                />
              ) : (
                <span style={{ color: "#d1d5db", fontSize: "14px" }}>선택된 이미지 없음</span>
              )}
            </div>
          </div>
        </Grid>

        {/* 파일 업로드 영역 */}
        <div
          onClick={openFilePicker}
          onDragOver={handleDragOver}
          onDrop={handleDrop}
          style={{
            border: "2px dashed #545b64",
            borderRadius: "8px",
            padding: "24px",
            textAlign: "center",
            cursor: "pointer",
            transition: "border-color 0.2s",
          }}
          onMouseOver={(e) =>
            (e.currentTarget.style.borderColor = "#0972d3")
          }
          onMouseOut={(e) =>
            (e.currentTarget.style.borderColor = "#545b64")
          }
        >
          <SpaceBetween size="xs">
            <Box fontSize="heading-m" textAlign="center">
              {"\uD83D\uDCC1"} 이미지 선택 또는 드래그
            </Box>
            <Box color="text-body-secondary" fontSize="body-s" textAlign="center">
              PNG, JPG, SVG (최대 2MB) | Ctrl+V로 붙여넣기
            </Box>
            {selectedFile && (
              <Box color="text-status-success" fontSize="body-s" textAlign="center">
                선택됨: {selectedFile.name}
              </Box>
            )}
          </SpaceBetween>
        </div>

        {/* 숨겨진 파일 입력 */}
        <input
          ref={fileInputRef}
          type="file"
          accept="image/png,image/jpeg,image/jpg,image/svg+xml"
          onChange={handleFileChange}
          style={{ display: "none" }}
        />

        {/* 에러 메시지 표시 */}
        {error && (
          <Alert
            type="error"
            dismissible
            onDismiss={() => setError(null)}
          >
            {error}
          </Alert>
        )}

        {/* 업로드 중 로딩 표시 */}
        {uploading && (
          <Box textAlign="center">
            <SpaceBetween size="xs" direction="horizontal" alignItems="center">
              <Spinner />
              <span>업로드 중...</span>
            </SpaceBetween>
          </Box>
        )}
      </SpaceBetween>
    </Modal>
  );
}

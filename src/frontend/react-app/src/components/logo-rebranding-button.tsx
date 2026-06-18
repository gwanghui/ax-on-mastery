import { useState, useContext } from "react";
import { Button } from "@cloudscape-design/components";
import { UserContext } from "../common/user-context";
import { UserRole } from "../common/types";
import LogoUploadModal from "./logo-upload-modal";

export interface LogoRebrandingButtonProps {
  onLogoUpdated?: () => void;
}

export default function LogoRebrandingButton({
  onLogoUpdated,
}: LogoRebrandingButtonProps) {
  const userContext = useContext(UserContext);
  const [modalVisible, setModalVisible] = useState(false);

  // Admin 권한 체크
  const isAdmin = userContext.userRoles.includes(UserRole.ADMIN);

  // Admin이 아니면 렌더링하지 않음
  if (!isAdmin) return null;

  return (
    <>
      <div
        style={{
          padding: "8px 16px",
        }}
      >
        <Button
          iconName="edit"
          variant="icon"
          onClick={() => setModalVisible(true)}
          ariaLabel="로고 변경"
        />
      </div>

      {modalVisible && (
        <LogoUploadModal
          visible={modalVisible}
          onDismiss={() => setModalVisible(false)}
          onSuccess={() => {
            setModalVisible(false);
            onLogoUpdated?.();
          }}
        />
      )}
    </>
  );
}

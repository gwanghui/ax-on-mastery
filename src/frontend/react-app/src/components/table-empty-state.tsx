import { Box, SpaceBetween } from "@cloudscape-design/components";
import RouterButton from "./wrappers/router-button";
import { Trans } from "react-i18next";

export const TableEmptyState = (props: {
  resourceName: string;
  createHref?: string;
  createText?: string;
}) => (
  <Box margin={{ vertical: "xs" }} textAlign="center" color="inherit">
    <SpaceBetween size="xxs">
      <div>
        <b>
          <Trans i18nKey="components.table.state.empty.no-resource-short"
            values={{ resourceName: props.resourceName }}
          />
        </b>
        <Box variant="p" color="inherit">
          <Trans i18nKey="components.table.state.empty.no-resource-long"
                 values={{ resourceName: props.resourceName }}
          />
        </Box>
      </div>
      {props.createHref && (
        <RouterButton href={props.createHref}>
          {props.createText ? (
            <>{props.createText}</>
          ) : (
            <>
              <Trans i18nKey="components.table.state.empty.create" values={{ resourceName: props.resourceName }}
              />
            </>
          )}
        </RouterButton>
      )}
    </SpaceBetween>
  </Box>
);

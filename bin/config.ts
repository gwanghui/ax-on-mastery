import { SupportedRegion, SystemConfig } from "../lib/shared/types";
import { existsSync, readFileSync, writeFileSync } from "fs";
import { copyFileSync } from "node:fs";

const DEPLOYMENT_STATE_FILE = "./deployment-state.json";
const DEFAULT_CONFIG_FILE_PATH = "./bin/config.json";

interface DeploymentState {
  withSagemaker: boolean;
}

export function getConfig(): SystemConfig {
  // WITH_SAGEMAKER 환경변수 확인
  const withSagemaker = process.env.WITH_SAGEMAKER?.toLowerCase() === "true";

  // 이전 배포 상태 확인
  let previousState: DeploymentState | null = null;
  if (existsSync(DEPLOYMENT_STATE_FILE)) {
    previousState = JSON.parse(
      readFileSync(DEPLOYMENT_STATE_FILE).toString("utf8")
    ) as DeploymentState;
  }

  // SageMaker가 이전에 배포되었는데 현재 비활성화하려는 경우 경고
  if (previousState?.withSagemaker && !withSagemaker) {
    console.warn(`
      ⚠️ WARNING: You are attempting to remove SageMaker Custom models that were previously deployed.
      This action will DELETE all SageMaker endpoints and associated resources.
      If this is not intended, please set WITH_SAGEMAKER=true environment variable.
      
      To proceed with deletion, please confirm this is intentional.
    `);

    if (process.env.CONFIRM_WITHOUT_SAGEMAKER !== "true") {
      console.error("Please set CONFIRM_WITHOUT_SAGEMAKER=true to proceed.");
      process.exit(1);
    }
  }

  // 현재 상태 저장
  writeFileSync(
    DEPLOYMENT_STATE_FILE,
    JSON.stringify({ withSagemaker }, null, 2)
  );

  // Check if the config file "bin/config.json" exists.
  if (existsSync(DEFAULT_CONFIG_FILE_PATH)) {
    console.info(
      "✅ INFO: The config file './bin/config.json' exists and will be used."
    );

    if (withSagemaker) {
      const config = JSON.parse(readFileSync(DEFAULT_CONFIG_FILE_PATH, 'utf8'));
      // deploySagemakerModels가 false면 true로 설정
      if (!config.rag.deploySagemakerModels) {
        console.info(
          "📌 INFO: The config file './bin/config.json' will be updated to deploy SageMaker models."
        );
        config.rag.deploySagemakerModels = true;
        writeFileSync(DEFAULT_CONFIG_FILE_PATH, JSON.stringify(config, null, 2));
      }
    } else {
      const config = JSON.parse(readFileSync(DEFAULT_CONFIG_FILE_PATH, 'utf8'));
      // deploySagemakerModels가 true면 false로 설정
      if (config.rag.deploySagemakerModels) {
        console.info(
          "📌 INFO: The config file './bin/config.json' will be updated to NOT deploy SageMaker models."
        );
        config.rag.deploySagemakerModels = false;
        writeFileSync(DEFAULT_CONFIG_FILE_PATH, JSON.stringify(config, null, 2));
      }
    }
  } else {
    console.warn(
      "️📌 INFO: The config file 'bin/config.json' does not exists and will be created according to the environment variables WITH_SAGEMAKER."
    );
    if (withSagemaker) {
      console.info(
        "📌 INFO: The config file 'bin/config-sagemaker.json' will be copied to 'bin/config.json' to be used."
      );
      copyFileSync("./bin/config-sagemaker.json", DEFAULT_CONFIG_FILE_PATH);
    } else {
      console.info(
        "📌 INFO: The config file 'bin/config-no-sagemaker.json' will be copied to 'bin/config.json' to be used."
      );
      copyFileSync("./bin/config-no-sagemaker.json", DEFAULT_CONFIG_FILE_PATH);
    }
  }

  // 환경변수에 따른 설정 파일 경로 결정
  // const configPath = withSagemaker
  //   ? "./bin/config-sagemaker.json"
  //   : "./bin/config-no-sagemaker.json";
  const configPath = DEFAULT_CONFIG_FILE_PATH;

  if (existsSync(configPath)) {
    return JSON.parse(
      readFileSync(configPath).toString("utf8")
    ) as SystemConfig;
  }
  // Default config - This has SageMaker custom model deployments.
  return {
    prefix: "",
    /* vpc: {
       vpcId: "vpc-00000000000000000",
       createVpcEndpoints: true,
       vpcDefaultSecurityGroup: "sg-00000000000"
    },*/
    privateWebsite: false,
    certificate: "",
    cfGeoRestrictEnable: false,
    cfGeoRestrictList: [],
    bedrock: {
      enabled: true,
      region: SupportedRegion.US_EAST_1,
    },
    internalGuardrails: {
      enabled: false
    },
    llms: {
      // sagemaker: [SupportedSageMakerModels.FalconLite]
      sagemaker: [],
    },
    rag: {
      enabled: false,
      engines: {
        aurora: {
          enabled: false,
        },
        opensearch: {
          enabled: false,
          allowFromPublic: true,
          serverful: false,
        },
        kendra: {
          enabled: false,
          createIndex: false,
          enterprise: false,
        },
        knowledgeBase: {
          enabled: false,
        },
        neo4j: {
          enabled: true,
        },
      },
      embeddingsModels: [
        // {
        //   provider: "sagemaker",
        //   name: "intfloat/multilingual-e5-large",
        //   dimensions: 1024,
        //   default: false,
        // },
        {
          provider: "sagemaker",
          name: "sentence-transformers/all-MiniLM-L6-v2",
          dimensions: 384,
          default: false,
        },
        {
          provider: "bedrock",
          name: "amazon.titan-embed-text-v1",
          dimensions: 1536,
          default: true,
        },
        {
          provider: "bedrock",
          name: "amazon.titan-embed-text-v2:0",
          dimensions: 1024,
          default: false,
        },
        //Support for inputImage is not yet implemented for amazon.titan-embed-image-v1
        {
          provider: "bedrock",
          name: "amazon.titan-embed-image-v1",
          dimensions: 1024,
        },
        {
          provider: "bedrock",
          name: "cohere.embed-english-v3",
          dimensions: 1024,
        },
        {
          provider: "bedrock",
          name: "cohere.embed-multilingual-v3",
          dimensions: 1024,
          default: true,
        },
        {
          provider: "openai",
          name: "text-embedding-ada-002",
          dimensions: 1536,
          default: false,
        },
      ],
      crossEncodingEnabled: false,
      crossEncoderModels: [
        // {
        //   provider: "sagemaker",
        //   name: "cross-encoder/ms-marco-MiniLM-L12-v2",
        //   default: false,
        // },
        {
          provider: "sagemaker",
          name: "Dongjin-kr/ko-reranker",
          default: true,
        },
        // {
        //   provider: "sagemaker",
        //   name: "BAAI/bge-reranker-v2-m3",
        //   default: false,
        // },
      ],
    },
  };
}

export const config: SystemConfig = getConfig();

import * as s3_assets from "aws-cdk-lib/aws-s3-assets";
import { Construct } from "constructs";
import * as path from "path";

/**
 * Agentic RAG Asset Construct
 *
 * Packages the agentic_rag agent code as a CDK S3 Asset.
 * The actual deployment is triggered by the Workspace creation API
 * (not during CDK deploy), following the same pipeline as user-uploaded agents.
 */
export class AgenticRagAssetConstruct extends Construct {
  public readonly agenticRagAssetBucket: string;
  public readonly agenticRagAssetKey: string;
  public readonly agenticRagAsset: s3_assets.Asset;

  constructor(scope: Construct, id: string) {
    super(scope, id);

    const agenticRagAsset = new s3_assets.Asset(this, "AgenticRagAsset", {
      path: path.join(__dirname, "agentic-rag"),
      exclude: [
        ".bedrock_agentcore",
        ".gitignore",
        "*.pyc",
        "__pycache__",
        ".pytest_cache",
        ".venv",
        ".env",
        "*.egg-info",
        "test_local.py",
        "*.zip",
      ],
    });

    this.agenticRagAsset = agenticRagAsset;
    this.agenticRagAssetBucket = agenticRagAsset.s3BucketName;
    this.agenticRagAssetKey = agenticRagAsset.s3ObjectKey;
  }
}

import * as cdk from "aws-cdk-lib";
import * as lambda from "aws-cdk-lib/aws-lambda";
// import * as s3assets from "aws-cdk-lib/aws-s3-assets";
import { Construct } from "constructs";

interface LayerProps {
  runtime: lambda.Runtime;
  architecture: lambda.Architecture;
  path: string;
  autoUpgrade?: boolean;
  command?: string[];
  user?: string;
}

export class Layer extends Construct {
  public layer: lambda.LayerVersion;

  constructor(scope: Construct, id: string, props: LayerProps) {
    super(scope, id);

    const { runtime, architecture, path, autoUpgrade, command, user } = props;

    const args = ["-t /asset-output/python", "--no-cache-dir"];
    if (autoUpgrade) {
      args.push("--upgrade");
    }

    // const layerAsset = new s3assets.Asset(this, "LayerAsset", {
    //   path,
    //   bundling: {
    //     image: runtime.bundlingImage,
    //     platform: architecture.dockerPlatform,
    //     command: command ?? [
    //       "bash",
    //       "-c",
    //       [
    //         `pip install -r requirements.txt ${args.join(" ")}`,
    //         // `export PYTHONPATH="/asset-output/python:$PYTHONPATH"`,
    //         // `python -m guardrails hub install hub://guardrails/regex_match`,
    //         `cd /asset-output/python`,
    //         // Remove sqlalchemy, used by Langchain when storing the memory using sql
    //         `rm -rf sqlalchemy*`,
    //         // Main impact of cold start is the file size. (faster to have the lambda regenerate them)
    //         `find . -name "*.pyc" -type f -delete`,
    //         `cd -`,
    //       ].join(" && "),
    //     ],
    //     outputType: cdk.BundlingOutput.AUTO_DISCOVER,
    //     ...(user && { user: user }), 
    //     securityOpt: "no-new-privileges:true",
    //     network: "host",
    //   },
    // });

    // const layer = new lambda.LayerVersion(this, "Layer", {
    //   code: lambda.Code.fromBucket(layerAsset.bucket, layerAsset.s3ObjectKey, layerAsset.s3ObjectVersion),
    //   // code: lambda.Code.fromAsset(path),
    //   compatibleRuntimes: [runtime],
    //   compatibleArchitectures: [architecture],
    //   removalPolicy: cdk.RemovalPolicy.DESTROY,
    // });

    const layer = new lambda.LayerVersion(this, "Layer", {
      code: lambda.Code.fromAsset(path, {
        bundling: {
          image: runtime.bundlingImage,
          platform: architecture.dockerPlatform,
          command: command ?? [
            "bash",
            "-c",
            [
              // pip 업그레이드를 --user 플래그와 함께 시도, 실패해도 계속 진행
              // "pip install --upgrade pip --user || true",
              `pip install -r requirements.txt ${args.join(" ")} --prefer-binary --only-binary=tiktoken || pip install -r requirements.txt ${args.join(" ")}`,
              // `pip install -r requirements.txt ${args.join(" ")}`,
              `cd /asset-output/python`,
              `rm -rf sqlalchemy*`,
              `find . -name "*.pyc" -type f -delete`,
              `cd -`,
            ].join(" && "),
          ],
          outputType: cdk.BundlingOutput.AUTO_DISCOVER,
          ...(user && { user: user }),
          securityOpt: "no-new-privileges:true",
          network: "host",
        },
      }),
      compatibleRuntimes: [runtime],
      compatibleArchitectures: [architecture],
      removalPolicy: cdk.RemovalPolicy.DESTROY,
    });

    this.layer = layer;
  }
}

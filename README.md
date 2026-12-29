# messaging-rabbitmq

> This repository is part of the open source project ILM. You can find more information about the project at the [ILM](https://github.com/OmniTrustILM/ilm) repository, including the contribution guide.

This repository holds `messaging-rabbitmq`, the [Helm](https://helm.sh/) chart of [RabbitMQ](https://www.rabbitmq.com/), the message broker of the ILM platform. The chart is part of the umbrella chart [`ilm`](https://github.com/OmniTrustILM/helm-charts/tree/main/charts/ilm) and can also be installed alone.

The [README of the chart](deploy/charts/messaging-rabbitmq/README.md) describes its installation and its parameters. The chart uses the image `hub.omnitrustregistry.com/ilm/rabbitmq`.

## Templates used by the ILM chart

The umbrella chart [`ilm`](https://github.com/OmniTrustILM/helm-charts/tree/main/charts/ilm) calls these named templates. A change of their name, arguments or output needs a change of the umbrella chart with the new version.

| Template | Arguments | Result |
|---|---|---|
| `messaging-rabbitmq.definitions.json` | `global`: global values; `messagingService`: values of this chart | RabbitMQ definitions: users, virtual host, exchanges, queues and bindings |
| `messaging-rabbitmq.rabbitmq.conf` | the same | `rabbitmq.conf` |

## Test

The render tests need Helm and Python:

```bash
python3 -m pip install -r tests/requirements.txt
python3 -m unittest discover -s tests -v
```

## Release

A push to `main` that changes the chart publishes its `-develop` version to `oci://hub.omnitrustregistry.com/ilm-helm`. To release:

1. Open a pull request from a branch whose name starts with `release` that sets the release version in `deploy/charts/messaging-rabbitmq/Chart.yaml`. When the image changed, the version is the plain `appVersion`, for example `4.4.2`. When only the chart changed, remove `-develop` and keep the counter, for example `4.4.2-1`.
2. Tag the merged commit with exactly that version. The tag run publishes the chart and signs it with cosign.
3. Set the next `-develop` version with the next change of the chart.

The charts are released in this order, each only when it changed:

1. `chart-lib` in [helm-common](https://github.com/OmniTrustILM/helm-common)
2. `messaging-rabbitmq` in this repository
3. the charts that depend on it: [`provisioning-rabbitmq`](https://github.com/OmniTrustILM/provisioning-rabbitmq) and `scheduler-service` in [scheduler](https://github.com/OmniTrustILM/scheduler)
4. the umbrella chart `ilm` in [helm-charts](https://github.com/OmniTrustILM/helm-charts)

## License

[Apache License 2.0](LICENSE.md)

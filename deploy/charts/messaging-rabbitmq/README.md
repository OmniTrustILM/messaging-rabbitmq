# Messaging - RabbitMQ - ILM

> This repository is part of the commercial open-source project ILM. You can find more information about the project at [ILM](https://github.com/OmniTrustILM/ilm) repository, including the contribution guide.

This is the [Helm](https://helm.sh/) chart of the message broker RabbitMQ. The umbrella chart [`ilm`](https://github.com/OmniTrustILM/helm-charts/tree/main/charts/ilm) installs it as the dependency `messagingService`: there, set the values of this chart under the key `messagingService` and the `global` values at the top level. The sections below install the chart alone.

## Prerequisites
- A Kubernetes version that the Kubernetes project still maintains
- Helm 3.8.0+
- PV provisioner support in the underlying infrastructure

## Using this Chart

### Installation

**Create namespace**

We’ll need to define a Kubernetes namespace where the resources created by the Chart should be installed:
```bash
kubectl create namespace ilm
```

**Create `values.yaml`**

> **Note**
> You can also use `--set` options to apply configuration for the chart.

Copy the default `values.yaml` from the Helm chart and modify the values accordingly:
```bash
helm show values oci://hub.omnitrustregistry.com/ilm-helm/messaging-rabbitmq --version <version> > values.yaml
```
Now edit the `values.yaml` according to your desired state. See [Configurable parameters](#configurable-parameters) for more information.

**Install**

For the basic installation, run:
```bash
helm install --namespace ilm -f values.yaml ilm-messaging-rabbitmq oci://hub.omnitrustregistry.com/ilm-helm/messaging-rabbitmq --version <version>
```

Replace `<version>` with a released version of the chart. Without `--version`, Helm takes the newest version without a suffix, so it does not find a release of the chart alone, which has a version such as `X.Y.Z-1`.

**Save your configuration**

Always make sure you save the `values.yaml` and all `--set` and `--set-file` options you used. You will need to use the same options when you upgrade to new versions with Helm. In case you are changing the configuration, save the new configuration.

### Upgrade

> **Warning**
> Be sure that you always save your previous configuration!

> **Warning**
> A saved `values.yaml` contains the image tag of the version it was saved from. Before upgrading to chart version 4.4.2, remove `image.tag` and `image.digest` from it, or set them to RabbitMQ 4.4.2. When a digest is set, it is used instead of the tag. The broker configuration of this chart has a setting that RabbitMQ 4.2 does not know, and a 4.2 broker does not start with it. Remove `curl.image.tag` as well to use the new curl image.

For upgrading the installation, update your configuration and run:
```bash
helm upgrade --namespace ilm -f values.yaml ilm-messaging-rabbitmq oci://hub.omnitrustregistry.com/ilm-helm/messaging-rabbitmq --version <version>
```

Before you upgrade a broker from before ILM 2.21.0, see [Converting to quorum queues](#converting-to-quorum-queues).

This chart no longer has the values `autoscaling.minReplicas`, `autoscaling.maxReplicas` and `autoscaling.targetCPUUtilizationPercentage`. Nothing read them; remove them from your `values.yaml`.

`nodeSelector`, `tolerations` and `affinity` now apply to the pod. If your `values.yaml` already has one of them, it takes effect with the upgrade.

With `global.messaging.remoteAccess`, the public address of the management interface stays `https://<host>/mq`, but RabbitMQ now handles the prefix `/mq` itself, and the API gateway no longer removes it. Only the address inside the cluster changes: `messaging-service:15672/api/overview` becomes `messaging-service:15672/mq/api/overview`. The broker restarts once. Upgrade the `api-gateway-kong` chart together with this one. Without remote access nothing changes.

### Converting to quorum queues

ILM 2.21.0 uses quorum queues. Convert a broker from an earlier version with [`scripts/update_messaging_from_2.20.0_to_2.21.0.py`](scripts/update_messaging_from_2.20.0_to_2.21.0.py), following the steps in [Quorum queues](https://github.com/OmniTrustILM/helm-charts/blob/main/charts/ilm/docs/upgrading.md#quorum-queues). The script pauses ILM, waits until the queues are empty, creates them again and starts ILM. With `persistence.enabled: false`, the broker loses the queues of the remote proxies when it restarts during the upgrade.

If the script stops before it changes anything, it starts ILM again. If it stops later, ILM stays paused: fix the cause and run the script again in the same directory to finish. A queue of a remote proxy empties only while that proxy is connected.

| Option | Use it when |
|---|---|
| `--vhost` | the virtual host (`global.messaging.virtualHost`) is not `/` |
| `--exchange`, `--proxy-exchange` | the exchanges are not `ilm` and `ilm-proxy`, for example `czertainly` and `czertainly-proxy` |
| `--ilm-namespace` | the broker runs in another namespace than ILM |
| `--drain-timeout` | the queues need more than 600 seconds to empty |

#### Your own messaging Secret

With `global.messaging.existingSecret`, also convert the definitions in your Secret, so that a rebuilt broker creates quorum queues:

```bash
(umask 077
 kubectl get secret <your-secret> --namespace <namespace> -o jsonpath='{.data.messaging\.definitions\.json}' \
  | base64 -d \
  | jq '.vhosts |= map(.metadata.default_queue_type = "quorum")
        | .queues |= map(.arguments += {"x-queue-type": "quorum", "x-delivery-limit": -1})' \
  > definitions.json)
```

Store the file as the `messaging.definitions.json` key of your Secret, then delete it: it contains the broker users' passwords.

#### Several broker nodes

Before ILM 2.21.0, additional broker nodes never joined the first one. If any are running, the script changes nothing and names their pods. Check the queues of each:

```bash
kubectl exec <pod> --namespace <namespace> -c rabbitmq -- rabbitmqctl list_queues -p <vhost> name messages
```

Let Core consume any messages, or move them to `messaging-statefulset-0`, for example with the [Shovel](https://www.rabbitmq.com/docs/shovel) plugin. When all those queues are empty, keep only the first node, delete the volumes of the others, and run the script again:

```bash
kubectl scale statefulset messaging-statefulset --replicas=1 --namespace <namespace>
kubectl delete pvc data-messaging-statefulset-<n> --namespace <namespace>
```

For a cluster, set `replicaCount` (`messagingService.replicaCount` in the ILM chart) to 3 or 5 before you upgrade. With two nodes, the queues stop when either node does.

### Uninstall

You can use the `helm uninstall` command to uninstall the application:
```bash
helm uninstall --namespace ilm ilm-messaging-rabbitmq
```

## Configurable parameters

You can find current values in the [values.yaml](values.yaml).
You can also specify each parameter using the `--set` or `--set-file` argument to `helm install`.

### Global parameters

Global values are used to define common parameters for the chart and all its sub-charts by exactly the same name.

| Parameter                                 | Default value | Description                                                           |
|-------------------------------------------|---------------|-----------------------------------------------------------------------|
| global.replicaCount                       | `1`           | Not used by the broker; see `replicaCount`                            |
| global.config.enabled                     | `false`       | Set to `true` by the `ilm` chart: the broker then reads `messaging-configmap` and the shared messaging Secret of that chart, and this chart renders none. The Secret is `messaging-secret` unless `global.messaging.existingSecret` names another. Leave `false` when you install the chart alone |
| global.image.registry                     | `""`          | Global docker registry name                                           |
| global.image.repository                   | `""`          | Global docker image repository name                                   |
| global.image.pullSecrets                  | `[]`          | Global array of secret names for image pull                           |
| global.volumes.ephemeral.type             | `""`          | Global ephemeral volume type to be used                               |
| global.volumes.ephemeral.sizeLimit        | `""`          | Global ephemeral volume size limit                                    |
| global.volumes.ephemeral.storageClassName | `""`          | Global ephemeral volume storage class name for `storage` type         |
| global.volumes.ephemeral.custom           | `{}`          | Global custom definition of the ephemeral volume for `custom` type    |
| global.messaging.remoteAccess             | `false`       | Enable remote access to the management interface under `/mq`           |
| global.messaging.username                 | `""`          | Username of the broker administrator                                  |
| global.messaging.password                 | `""`          | Password of the broker administrator                                  |
| global.messaging.provisionerUsername, global.messaging.provisionerPassword | not set       | Broker user of the provisioning service                               |
| global.messaging.proxyUsername, global.messaging.proxyPassword | not set       | Broker user of the remote proxies                                     |
| global.messaging.coreUsername, global.messaging.corePassword | not set       | Broker user of Core                                                   |
| global.messaging.timeQualityMonitorUsername, global.messaging.timeQualityMonitorPassword | not set       | Broker user of the time-quality monitor                               |
| global.messaging.virtualHost              | not set       | Virtual host of the broker                                            |
| global.httpProxy                          | `""`          | Not read by this chart                                                |
| global.httpsProxy                         | `""`          | Not read by this chart                                                |
| global.noProxy                            | `""`          | Not read by this chart                                                |
| global.initContainers                     | `[]`          | Global init containers                                                |
| global.sidecarContainers                  | `[]`          | Global sidecar containers                                             |
| global.additionalVolumes                  | `[]`          | Global additional volumes                                             |
| global.additionalVolumeMounts             | `[]`          | Global additional volume mounts                                       |
| global.additionalPorts                    | `[]`          | Global additional ports                                               |
| global.additionalEnv.variables            | `[]`          | Global additional environment variables                               |
| global.additionalEnv.secrets              | `[]`          | Global additional environment secrets                                 |
| global.additionalEnv.configMaps           | `[]`          | Global additional environment config maps                             |

### Local parameters

The following values may be configured:

| Parameter                                    | Default value             | Description                                                                                                            |
|----------------------------------------------|---------------------------|------------------------------------------------------------------------------------------------------------------------|
| nameOverride                                 | `messaging-rabbitmq`                      | Override for the chart name. Used as the `app.kubernetes.io/name` selector label value and as input to the fullname helper. Pinned to keep selectors stable across chart renames; changing this requires manual cleanup of existing Deployments. |
| fullnameOverride                             | `""`                                      | Override for the fully qualified app name.                                                                             |
| replicaCount                                 | `1`                       | Number of broker nodes: 1, 3 or 5                                                                                      |
| terminationGracePeriodSeconds                | `600`                     | Grace period of a stopping node; all but its last 60 seconds are spent waiting for every quorum queue to keep a majority |
| image.registry                               | `hub.omnitrustregistry.com`               | Docker registry name for the image                                                                                     |
| image.repository                             | `ilm`              | Docker image repository name                                                                                           |
| image.name                                   | `rabbitmq`     | Docker image name                                                                                                      |
| image.tag                                    | `4.4.2`                   | Docker image tag                                                                                                       |
| image.digest                                 | `""`                      | Docker image digest, will override tag if specified                                                                    |
| image.pullPolicy                             | `IfNotPresent`            | Image pull policy                                                                                                      |
| image.pullSecrets                            | `[]`                      | Array of secret names for image pull                                                                                   |
| image.command                                | `[]`                      | Override the default command                                                                                           |
| image.args                                   | `[]`                      | Override the default args                                                                                              |
| image.securityContext.runAsNonRoot           | `true`                    | Run the container as non-root user                                                                                     |
| image.securityContext.readOnlyRootFilesystem | `true`                    | Run the container with read-only root filesystem                                                                       |
| image.resources                              | `{}`                      | The resources for the container                                                                                        |
| curl.image.*                                 | see `values.yaml`         | Image of the `helm test` Pod. Only `registry`, `repository`, `name`, `tag` and `digest` are read                       |
| podLabels                                    | `{}`                      | Additional labels for the pod                                                                                          |
| podAnnotations                               | `{}`                      | Additional annotations for the pod                                                                                     |
| podSecurityContext.fsGroup                   | `999`                     | File system group for the pod                                                                                          |
| nodeSelector                                 | `{}`                      | Node selector of the pod                                                                                               |
| tolerations                                  | `[]`                      | Tolerations of the pod                                                                                                 |
| affinity                                     | `{}`                      | Affinity of the pod                                                                                                    |
| autoscaling.enabled                          | `false`                   | Leaves `replicas` out of the StatefulSet, so that an autoscaler of your own controls it. This chart does not render an autoscaler |
| volumes.ephemeral.type                       | `memory`                  | Ephemeral volume type to be used                                                                                       |
| volumes.ephemeral.sizeLimit                  | `"1Mi"`                   | Ephemeral volume size limit                                                                                            |
| volumes.ephemeral.storageClassName           | `""`                      | Ephemeral volume storage class name for `storage` type                                                                 |
| volumes.ephemeral.custom                     | `{}`                      | Custom definition of the ephemeral volume for `custom` type                                                            |
| logging.level                                | `"info"`                  | Allowed values are `info`, `error`, `warning`, `debug`                                                                 |
| service.client.type                          | `"ClusterIP"`             | Type of the service that is exposed                                                                                    |
| service.client.http.port                     | `15672`                   | Http port number of the exposed service                                                                                |
| service.client.amqp.port                     | `5672`                    | Amqp port number of the exposed service                                                                                |
| serviceAccount.create                        | `true`                    | The service account is always rendered. `false` only changes its name to `default` when `serviceAccount.name` is empty |
| serviceAccount.annotations                   | `{}`                      | Annotations to add to the service account                                                                              |
| serviceAccount.name                          | `"messaging-rabbitmq-sa"` | The name of the service account to use. If not set and create is true, a name is generated using the fullname template |

#### Customization parameters

| Parameter                | Default value | Description                        |
|--------------------------|---------------|------------------------------------|
| initContainers           | `[]`          | Init containers                    |
| sidecarContainers        | `[]`          | Sidecar containers                 |
| additionalVolumes        | `[]`          | Additional volumes                 |
| additionalVolumeMounts   | `[]`          | Additional volume mounts           |
| additionalPorts          | `[]`          | Additional ports                   |
| additionalEnv.variables  | `[]`          | Additional environment variables   |
| additionalEnv.secrets    | `[]`          | Additional environment secrets     |
| additionalEnv.configMaps | `[]`          | Additional environment config maps |

#### RabbitMQ associated parameters

| Parameter                        | Default value                                           | Description                                               |
|----------------------------------|---------------------------------------------------------|-----------------------------------------------------------|
| service.headless.epmd.port       | `4369`                                                  | EPMD Discovery service port                               |
| service.headless.clusterRpc.port | `25672`                                                 | Cluster RPC service port                                  |
| persistence.enabled              | `true`                                                  | Enable persistence for RabbitMQ                           |
| persistence.storageClassName     | `""`                                                    | Storage class name for RabbitMQ persistence               |
| persistence.selector             | `{}`                                                    | Label selector for an existing PersistentVolume. With a selector, no volume is provisioned dynamically |
| persistence.accessModes          | `["ReadWriteOnce"]`                                     | Access mode for RabbitMQ persistence                      |
| persistence.existingClaim        | `""`                                                    | Existing claim name for RabbitMQ persistence              |
| persistence.size                 | `1Gi`                                                   | Size for RabbitMQ persistence                             |
| persistence.annotations          | `{}`                                                    | Annotations for RabbitMQ persistence                      |
| clustering.domain                | `cluster.local`                                         | Cluster domain of Kubernetes, for the DNS names of the broker nodes |
| messaging.remoteAccess           | `false`                                                 | Not read by this chart. Use `global.messaging.remoteAccess` |
| messaging.username               | `"admin"`                                               | Username of the broker administrator                      |
| messaging.password               | `"admin"`                                               | Password of the broker administrator                      |
| messaging.provisionerUsername, messaging.provisionerPassword | `"provisioner"`                                         | Broker user of the provisioning service                   |
| messaging.proxyUsername, messaging.proxyPassword | `"proxy"`                                               | Broker user of the remote proxies                         |
| messaging.coreUsername, messaging.corePassword | `"core"`                                                | Broker user of Core                                       |
| messaging.timeQualityMonitorUsername, messaging.timeQualityMonitorPassword | `"time-quality-monitor"`                                | Broker user of the time-quality monitor                   |
| messaging.virtualHost            | `"/"`                                                   | Virtual host of the broker                                |
| messaging.enableFlags            | `true`                                                  | Enables the feature flags of RabbitMQ after the start     |
| messaging.erlang.cookie          | `"c4eGHK4gM3v+5BHTFkGaRzqNQu0JcokVJkFK7CmJ"`            | Erlang cookie for RabbitMQ cluster communication          |
| messaging.plugins.enabled        | `"[rabbitmq_peer_discovery_k8s, rabbitmq_management]."` | Enabled plugins for RabbitMQ cluster                      |

#### Probes parameters

For more details about probes, see the [Kubernetes documentation](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

| Parameter                                  | Default value | Description                                                                        |
|--------------------------------------------|---------------|------------------------------------------------------------------------------------|
| image.probes.liveness.enabled              | `false`       | Enable/disable liveness probe                                                      |
| image.probes.liveness.custom               | `{}`          | Custom liveness probe command. When defined, it will override the default command  |
| image.probes.liveness.initialDelaySeconds  | `120`         | Initial delay seconds for liveness probe                                           |
| image.probes.liveness.timeoutSeconds       | `20`          | Timeout seconds for liveness probe                                                 |
| image.probes.liveness.periodSeconds        | `30`          | Period seconds for liveness probe                                                  |
| image.probes.liveness.successThreshold     | `1`           | Success threshold for liveness probe                                               |
| image.probes.liveness.failureThreshold     | `6`           | Failure threshold for liveness probe                                               |
| image.probes.readiness.enabled             | `true`        | Enable/disable readiness probe                                                     |
| image.probes.readiness.custom              | `{}`          | Custom readiness probe. When defined, it replaces the default check of the AMQP port |
| image.probes.readiness.initialDelaySeconds | `10`          | Initial delay seconds for readiness probe                                          |
| image.probes.readiness.timeoutSeconds      | `20`          | Timeout seconds for readiness probe                                                |
| image.probes.readiness.periodSeconds       | `30`          | Period seconds for readiness probe                                                 |
| image.probes.readiness.successThreshold    | `1`           | Success threshold for readiness probe                                              |
| image.probes.readiness.failureThreshold    | `3`           | Failure threshold for readiness probe                                              |
| image.probes.startup.enabled               | `true`        | Enable/disable startup probe                                                       |
| image.probes.startup.custom                | `{}`          | Custom startup probe command. When defined, it will override the default command   |
| image.probes.startup.initialDelaySeconds   | `15`          | Initial delay seconds for startup probe                                            |
| image.probes.startup.timeoutSeconds        | `5`           | Timeout seconds for startup probe                                                  |
| image.probes.startup.periodSeconds         | `10`          | Period seconds for startup probe                                                   |
| image.probes.startup.successThreshold      | `1`           | Success threshold for startup probe                                                |
| image.probes.startup.failureThreshold      | `45`          | Failure threshold for startup probe                                                |

### Additional parameters

Additional parameters may be found in the [values.yaml](values.yaml) and dependencies.
See dependent charts for the description of available parameters.

## Persistence

The [RabbitMQ image](https://hub.docker.com/_/rabbitmq) stores the RabbitMQ data and configurations at the `/var/lib/rabbitmq/` path of the container.

By default, the volume is created using dynamic volume provisioning. However, an existing `PersistentVolumeClaim` can be used, or persistence can be turned off.

### Using existing PersistentVolumeClaim

To use an existing `PersistentVolumeClaim`, specify the `persistence.existingClaim` parameter.

### Disabling persistence

Persistence can be disabled by setting the `persistence.enabled` parameter to `false`.

### Persistence in the ILM chart

The `persistence` values also apply when this chart is part of the `ilm` chart. Set them there under `messagingService.persistence`.

## Existing messaging Secret

| Parameter | Default | Description |
| --- | --- | --- |
| `global.messaging.existingSecret` | `""` | Existing shared bundle; takes precedence over the local name |
| `messaging.existingSecret` | `""` | Existing namespace-local messaging bundle |

A selected name suppresses the matching generated messaging Secret. Empty names preserve the current global/local ownership rules. Keep the complete existing key schema: scheduler uses `messaging.username`/`messaging.password`; provisioning uses `messaging.provisioner.username`/`messaging.provisioner.password` and `messaging.proxy.username`/`messaging.proxy.password`; RabbitMQ uses `messaging.username`, `messaging.password`, `messaging.cookie` and `messaging.definitions.json`. The RabbitMQ definitions key contains the complete definitions JSON. A Secret that you share with the `ilm` chart also needs `messaging.core.username` and `messaging.core.password` for Core. If the time-quality monitor is enabled, it also needs `messaging.time-quality-monitor.username` and `messaging.time-quality-monitor.password`. With `authentication: entraId`, Core, the scheduler and the time-quality monitor do not read messaging credentials. The Helm connection test also consumes referenced credentials. The name must differ from `messaging-secret` and from `messaging-secret-messaging-rabbitmq` when you install the chart alone, or `messaging-secret-messagingservice` in the `ilm` chart. Existing Secrets must be ready before starting workloads; external credential changes require an explicit rollout.

With `global.config.enabled: true`, select `global.messaging.existingSecret` for shared ownership. A local-only name is rejected in this mode. Pin the chart version explicitly when using these references; chart-only packaging suffixes are SemVer prerelease identifiers.

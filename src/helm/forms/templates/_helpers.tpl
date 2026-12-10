{{/*
Expand the name of the chart.
*/}}
{{- define "forms.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
We truncate at 63 chars because some Kubernetes name fields are limited to this (by the DNS naming spec).
If release name contains chart name it will be used as a full name.
*/}}
{{- define "forms.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- if contains $name .Release.Name }}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}
{{- end }}

{{/*
Create chart name and version as used by the chart label.
*/}}
{{- define "forms.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
forms.labels
*/}}
{{- define "forms.labels" -}}
helm.sh/chart: {{ include "forms.chart" . }}
{{ include "forms.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "forms.selectorLabels" -}}
app.kubernetes.io/name: {{ include "forms.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
transform dictionnary of environment variables
Usage : {{ include "forms.env.transformDict" .Values.envVars }}

Example:
envVars:
  # Using simple strings as env vars
  ENV_VAR_NAME: "envVar value"
  # Using a value from a configMap
  ENV_VAR_FROM_CM:
    configMapKeyRef:
      name: cm-name
      key: "key_in_cm"
  # Using a value from a secret
  ENV_VAR_FROM_SECRET:
    secretKeyRef:
      name: secret-name
      key: "key_in_secret"
*/}}
{{- define "forms.env.transformDict" -}}
{{- range $key, $value := . }}
- name: {{ $key | quote }}
{{- if $value | kindIs "map" }}
  valueFrom: {{ $value | toYaml | nindent 4 }}
{{- else }}
  value: {{ $value | quote }}
{{- end }}
{{- end }}
{{- end }}

{{/*
forms env vars

Requires array with top level scope and component values
*/}}
{{- define "forms.common.env" -}}
{{- $workerScope := index . 1 -}}
{{- include "forms.env.transformDict" $workerScope.envVars -}}
{{- end }}

{{/*
Common labels

Requires array with top level scope and component name
*/}}
{{- define "forms.common.labels" -}}
{{- $topLevelScope := index . 0 -}}
{{- $component := index . 1 -}}
{{- include "forms.labels" $topLevelScope }}
app.kubernetes.io/component: {{ $component }}
{{- end }}

{{/*
Common selector labels

Requires array with top level scope and component name
*/}}
{{- define "forms.common.selectorLabels" -}}
{{- $topLevelScope := index . 0 -}}
{{- $component := index . 1 -}}
{{- include "forms.selectorLabels" $topLevelScope }}
app.kubernetes.io/component: {{ $component }}
{{- end }}

{{- define "forms.probes.abstract" -}}
{{- if .exec -}}
exec:
{{- toYaml .exec | nindent 2 }}
{{- else if .tcpSocket -}}
tcpSocket:
{{- toYaml .tcpSocket | nindent 2 }}
{{- else -}}
httpGet:
  path: {{ .path }}
  port: {{ .targetPort }}
{{- end }}
initialDelaySeconds: {{ .initialDelaySeconds | eq nil | ternary 0 .initialDelaySeconds }}
timeoutSeconds: {{ .timeoutSeconds | eq nil | ternary 1 .timeoutSeconds }}
periodSeconds: {{ .periodSeconds | eq nil | ternary 1 .periodSeconds }}
failureThreshold: {{ .failureThreshold | eq nil | ternary 1 .failureThreshold }}
{{- end }}

{{/*
Full name for the backend

Requires top level scope
*/}}
{{- define "forms.backend.fullname" -}}
{{ include "forms.fullname" . }}-backend
{{- end }}

{{/*
Full name for the frontend

Requires top level scope
*/}}
{{- define "forms.frontend.fullname" -}}
{{ include "forms.fullname" . }}-frontend
{{- end }}

{{/*
Full name for the Posthog

Requires top level scope
*/}}
{{- define "forms.posthog.fullname" -}}
{{ include "forms.fullname" . }}-posthog
{{- end }}

{{/*
Container image and pull policy of a component, falling back to the top level
image values.

Usage : {{ include "forms.image" (list . .Values.backend) }}
*/}}
{{- define "forms.image" -}}
{{- $top := index . 0 -}}
{{- $image := (index . 1).image | default dict -}}
image: "{{ $image.repository | default $top.Values.image.repository }}:{{ $image.tag | default $top.Values.image.tag }}"
imagePullPolicy: {{ $image.pullPolicy | default $top.Values.image.pullPolicy }}
{{- end }}

{{/*
imagePullSecrets of every pod, from image.credentials.name

Requires top level scope
*/}}
{{- define "forms.imagePullSecrets" -}}
{{- with (.Values.image.credentials | default dict).name }}
imagePullSecrets:
  - name: {{ . }}
{{- end }}
{{- end }}

{{/*
Volume mounts of a component: a writable /tmp (the root filesystem is read-only), persistence, extraVolumeMounts and, for the
backend web pods, the theme customization file.

Usage : {{ include "forms.volumeMounts" (dict "values" .Values.backend "theme" true) }}
*/}}
{{- define "forms.volumeMounts" -}}
- name: tmp
  mountPath: /tmp
{{- range $name, $volume := .values.persistence }}
- name: "{{ $name }}"
  mountPath: "{{ $volume.mountPath }}"
{{- end }}
{{- range .values.extraVolumeMounts }}
- name: {{ .name }}
  mountPath: {{ .mountPath }}
  subPath: {{ .subPath | default "" }}
  readOnly: {{ .readOnly | default false }}
{{- end }}
{{- if and .theme .values.themeCustomization .values.themeCustomization.enabled }}
- name: theme-customization
  mountPath: {{ .values.themeCustomization.mount_path }}
  readOnly: true
{{- end }}
{{- end }}

{{/*
Volumes of a component, matching "forms.volumeMounts".

Usage : {{ include "forms.volumes" (dict "top" . "values" .Values.backend "fullName" $fullName "theme" true) }}
*/}}
{{- define "forms.volumes" -}}
{{- $fullName := .fullName -}}
- name: tmp
  emptyDir: {}
{{- range $name, $volume := .values.persistence }}
- name: "{{ $name }}"
  {{- if eq $volume.type "emptyDir" }}
  emptyDir: {}
  {{- else }}
  persistentVolumeClaim:
    claimName: "{{ $fullName }}-{{ $name }}"
  {{- end }}
{{- end }}
{{- range .values.extraVolumes }}
- name: {{ .name }}
  {{- if .existingClaim }}
  persistentVolumeClaim:
    claimName: {{ .existingClaim }}
  {{- else if .hostPath }}
  hostPath:
    {{- toYaml .hostPath | nindent 4 }}
  {{- else if .csi }}
  csi:
    {{- toYaml .csi | nindent 4 }}
  {{- else if .configMap }}
  configMap:
    {{- toYaml .configMap | nindent 4 }}
  {{- else if .secret }}
  secret:
    {{- toYaml .secret | nindent 4 }}
  {{- else if .emptyDir }}
  emptyDir:
    {{- toYaml .emptyDir | nindent 4 }}
  {{- else }}
  emptyDir: {}
  {{- end }}
{{- end }}
{{- if and .theme .values.themeCustomization .values.themeCustomization.enabled }}
- name: theme-customization
  configMap:
    name: {{ include "forms.fullname" .top }}-theme-customization
{{- end }}
{{- end }}

{{/*
One path of an Ingress rule.

Usage : {{ include "forms.ingress.path" (dict "path" "/api" "service" $name "port" 80) }}
*/}}
{{- define "forms.ingress.path" -}}
- path: {{ .path | quote }}
  pathType: {{ .pathType | default "Prefix" }}
  backend:
    service:
      name: {{ .service }}
      port:
        number: {{ .port }}
{{- end }}

{{/*
TLS section of an Ingress.

Usage : {{ include "forms.ingress.tls" (dict "ingress" .Values.ingress "host" $host "defaultSecretName" $name) }}
*/}}
{{- define "forms.ingress.tls" -}}
{{- if .ingress.tls.enabled }}
tls:
  {{- if .host }}
  - secretName: {{ .ingress.tls.secretName | default .defaultSecretName | quote }}
    hosts:
      - {{ .host | quote }}
  {{- end }}
  {{- range .ingress.tls.additional }}
  - hosts:
      {{- range .hosts }}
      - {{ . | quote }}
      {{- end }}
    secretName: {{ .secretName }}
  {{- end }}
{{- end }}
{{- end }}

{{/*
Default liveness/readiness probe of a celery worker: ping its own node.

Usage : {{ include "forms.celery.pingProbe" (dict "app" "forms_project.celery_app" "node" "forms-default") }}
*/}}
{{- define "forms.celery.pingProbe" -}}
exec:
  command:
    - /bin/sh
    - -c
    - celery -A {{ .app }} inspect ping -d {{ .node }}@$HOSTNAME
initialDelaySeconds: 30
periodSeconds: 60
timeoutSeconds: 15
failureThreshold: 3
{{- end }}

{{/*
Pod template of a one-off backend job (migrate, createsuperuser, job, cronjobs).

Usage : {{ include "forms.backend.jobPodTemplate" (dict "top" . "component" $component "command" $command "restartPolicy" "Never") }}
*/}}
{{- define "forms.backend.jobPodTemplate" -}}
{{- $top := .top -}}
{{- $backend := $top.Values.backend -}}
{{- $envVars := include "forms.common.env" (list $top $backend) -}}
metadata:
  annotations:
    {{- with $backend.podAnnotations }}
    {{- toYaml . | nindent 4 }}
    {{- end }}
  labels:
    {{- include "forms.common.selectorLabels" (list $top .component) | nindent 4 }}
spec:
  {{- include "forms.imagePullSecrets" $top | nindent 2 }}
  shareProcessNamespace: {{ $backend.shareProcessNamespace }}
  containers:
    {{- with $backend.sidecars }}
      {{- toYaml . | nindent 4 }}
    {{- end }}
    - name: {{ $top.Chart.Name }}
      {{- include "forms.image" (list $top $backend) | nindent 6 }}
      {{- with .command }}
      command:
        {{- toYaml . | nindent 8 }}
      {{- end }}
      env:
        {{- if $envVars }}
        {{- $envVars | indent 8 }}
        {{- end }}
      {{- with $backend.securityContext }}
      securityContext:
        {{- toYaml . | nindent 8 }}
      {{- end }}
      {{- with $backend.resources }}
      resources:
        {{- toYaml . | nindent 8 }}
      {{- end }}
      volumeMounts:
        {{- include "forms.volumeMounts" (dict "values" $backend) | nindent 8 }}
  {{- with $backend.nodeSelector }}
  nodeSelector:
    {{- toYaml . | nindent 4 }}
  {{- end }}
  {{- with $backend.affinity }}
  affinity:
    {{- toYaml . | nindent 4 }}
  {{- end }}
  {{- with $backend.tolerations }}
  tolerations:
    {{- toYaml . | nindent 4 }}
  {{- end }}
  restartPolicy: {{ .restartPolicy | default "Never" }}
  volumes:
    {{- include "forms.volumes" (dict "top" $top "values" $backend "fullName" (include "forms.backend.fullname" $top)) | nindent 4 }}
{{- end }}

{{/*
HorizontalPodAutoscaler of a Deployment.

Usage : {{ include "forms.hpa" (list . "backend" $fullName .Values.backend.autoscaling) }}
*/}}
{{- define "forms.hpa" -}}
{{- $top := index . 0 -}}
{{- $component := index . 1 -}}
{{- $fullName := index . 2 -}}
{{- $autoscaling := index . 3 -}}
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: {{ $fullName }}
  namespace: {{ $top.Release.Namespace | quote }}
  labels:
    {{- include "forms.common.labels" (list $top $component) | nindent 4 }}
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: {{ $fullName }}
  minReplicas: {{ $autoscaling.minReplicas }}
  maxReplicas: {{ $autoscaling.maxReplicas }}
  metrics:
    {{- with $autoscaling.targetCPUUtilizationPercentage }}
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: {{ . }}
    {{- end }}
    {{- with $autoscaling.targetMemoryUtilizationPercentage }}
    - type: Resource
      resource:
        name: memory
        target:
          type: Utilization
          averageUtilization: {{ . }}
    {{- end }}
{{- end }}

{{/*
Service proxying to PostHog (ExternalName by default).

Usage : {{ include "forms.posthog.service" (list . "proxy" .Values.posthog.service) }}
*/}}
{{- define "forms.posthog.service" -}}
{{- $top := index . 0 -}}
{{- $suffix := index . 1 -}}
{{- $service := index . 2 -}}
apiVersion: v1
kind: Service
metadata:
  name: {{ include "forms.posthog.fullname" $top }}-{{ $suffix }}
  namespace: {{ $top.Release.Namespace | quote }}
  labels:
    {{- include "forms.common.labels" (list $top "posthog") | nindent 4 }}
  {{- with $service.annotations }}
  annotations:
    {{- toYaml . | nindent 4 }}
  {{- end }}
spec:
  type: {{ $service.type }}
  {{- if eq $service.type "ExternalName" }}
  externalName: {{ $service.externalName }}
  {{- end }}
  ports:
    - port: {{ $service.port }}
      targetPort: {{ $service.targetPort | default $service.port }}
      protocol: TCP
      name: https
{{- end }}

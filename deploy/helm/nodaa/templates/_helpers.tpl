{{- define "nodaa.labels" -}}
app.kubernetes.io/name: nodaa
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Values.image.tag | default .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
nodaa/environment: {{ .Values.environment }}
{{- end -}}

{{- define "nodaa.image" -}}
{{ .Values.image.repository }}:{{ .Values.image.tag | default .Chart.AppVersion }}
{{- end -}}

{{- define "nodaa.podSecurity" -}}
securityContext:
  runAsNonRoot: true
  seccompProfile: { type: RuntimeDefault }
{{- end -}}

{{- define "nodaa.containerSecurity" -}}
securityContext:
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities: { drop: ["ALL"] }
{{- end -}}

{{- define "nodaa.env" -}}
envFrom:
  - secretRef: { name: {{ .Release.Name }}-app }
env:
  - { name: DJANGO_SETTINGS_MODULE, value: config.settings.prod }
  - { name: DJANGO_ALLOWED_HOSTS, value: {{ .Values.host | quote }} }
  - { name: CSRF_TRUSTED_ORIGINS, value: {{ printf "https://%s" .Values.host | quote }} }
{{- end -}}

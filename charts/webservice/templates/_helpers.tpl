{{- define "webservice.name" -}}
{{- .Release.Name -}}
{{- end -}}

{{- define "webservice.labels" -}}
app.kubernetes.io/name: {{ include "webservice.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/part-of: launchpad
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version }}
launchpad.io/team: {{ required "global.team is required" .Values.global.team | quote }}
launchpad.io/service: {{ include "webservice.name" . }}
launchpad.io/environment: {{ .Values.global.environment | quote }}
{{- end -}}

{{- define "webservice.selectorLabels" -}}
app.kubernetes.io/name: {{ include "webservice.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{- define "webservice.host" -}}
{{- if .Values.ingress.host -}}
{{- .Values.ingress.host -}}
{{- else -}}
{{- printf "%s.%s.%s" (include "webservice.name" .) .Values.global.environment .Values.global.baseDomain -}}
{{- end -}}
{{- end -}}

{{- define "webservice.image" -}}
{{- $registry := .Values.global.registry -}}
{{- if $registry -}}
{{- printf "%s/%s:%s" $registry .Values.image.repository (required "image.tag is required" .Values.image.tag | toString) -}}
{{- else -}}
{{- printf "%s:%s" .Values.image.repository (required "image.tag is required" .Values.image.tag | toString) -}}
{{- end -}}
{{- end -}}

{{- define "webservice.bucketClaim" -}}
{{- printf "%s-bucket" (include "webservice.name" .) -}}
{{- end -}}

{{- define "webservice.postgresClaim" -}}
{{- printf "%s-postgres" (include "webservice.name" .) -}}
{{- end -}}

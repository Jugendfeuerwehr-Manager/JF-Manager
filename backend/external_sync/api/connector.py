from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from external_sync.models import ConnectorDevice
from external_sync.mp_feuer.enrollment import EnrollmentError, enroll


class ConnectorEnrollThrottle(AnonRateThrottle):
    """Begrenzt das Raten von Kopplungscodes je IP-Adresse."""

    scope = "connector_enroll"
    rate = "10/min"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class ConnectorEnrollSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=200)
    csr = serializers.CharField(max_length=10000)
    name = serializers.CharField(max_length=200, required=False, allow_blank=True)
    connector_version = serializers.CharField(max_length=50, required=False, allow_blank=True)


class ConnectorEnrollView(APIView):
    """POST /api/v1/connector/enroll/: tauscht einen Einmal-Kopplungscode gegen ein Gerätezertifikat.

    Begründung für AllowAny ohne Sitzung: Der Connector ist ein Windows-Dienst ohne Benutzerkonto.
    Er sendet keine Cookies (kein CSRF-Risiko) und erhält nur ein Client-Zertifikat, das ausschließlich
    am Connector-Gateway (/ws/connector/) gilt, keine Anmeldung an der API. Der Code wurde vorher von
    einer Person mit Recht ``external_sync.change_syncjob`` erzeugt, ist 24 h gültig und einmalig.
    """

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ConnectorEnrollThrottle]

    def post(self, request):
        data = ConnectorEnrollSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            result = enroll(
                token=data.validated_data["token"],
                csr_pem=data.validated_data["csr"],
                name=data.validated_data.get("name", ""),
                connector_version=data.validated_data.get("connector_version", ""),
            )
        except EnrollmentError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(result, status=status.HTTP_201_CREATED)


class ConnectorDeviceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConnectorDevice
        fields = [
            "id",
            "name",
            "status",
            "cert_fingerprint",
            "cert_not_after",
            "protocol_version",
            "connector_version",
            "schema_state",
            "schema_version",
            "schema_details",
            "last_seen_at",
            "last_acked_seq",
            "created_at",
        ]
        read_only_fields = fields

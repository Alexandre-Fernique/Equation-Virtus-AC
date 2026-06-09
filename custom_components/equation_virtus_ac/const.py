"""Constants for Equation Virtus AC."""

from __future__ import annotations

from logging import getLogger

DOMAIN = "equation_virtus_ac"
LOGGER = getLogger(__package__)

CONF_USERNAME = "username"
CONF_PASSWORD = "password"

ENKI_OIDC_URL = (
    "https://keycloak-prod.iot.leroymerlin.fr/realms/enki/"
    "protocol/openid-connect/token"
)
ENKI_URL = "https://enki.api.devportal.adeo.cloud"

ENKI_HOME_API_KEY = "FULsxyI3x1f7MtLVOsP6V1DeAPmBQJCB"
ENKI_BFF_API_KEY = "Bco7qBHRHOQiSVcEHdgS0rijpebMBwkB"
ENKI_NODE_API_KEY = "UBb0Kv6xXpG6bOvD8VZ9A63uxqQ4G1A3"
ENKI_REFERENTIEL_API_KEY = "3uk9rlaIUgBsz1tEPV7GQMhhGfRwPFJY"
ENKI_LIGHTS_API_KEY = "3OVsNulRsUXfr7Hze54OHx8l6qDu2UcE"
ENKI_EQUATION_AIRCO_URL = (
    "https://enki.api.devportal.adeo.cloud/api-enki-equation-airco-prod/v1"
)
ENKI_EQUATION_AIRCO_API_KEY = "Nntj37xS5lih1qqFy8SbyHWKG5NEhSCm"

SCAN_INTERVAL_SECONDS = 60

DEVICE_TYPE_AC = "air_conditioners"
MODEL_VIRTUS = "AD-WMACKC-U1"

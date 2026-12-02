"""MP-FEUER-Connector: Serverseite (Enrollment, WSS-Gateway, Change-Capture, idempotentes Anwenden).

Die Merge-Entscheidung trifft der Connector bei der Wehr; der Server wendet nur an und meldet
Änderungen aus dem JF Manager über einen transaktionalen Ausgang (``SyncOutboxEvent``).
"""

PROTOCOL_VERSION = 1

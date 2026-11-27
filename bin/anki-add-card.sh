#!/usr/bin/env bash
# ==============================================================================
# anki-add-card.sh - Quick CLI card injection via AnkiConnect
# Usage:
#   anki-add-card.sh "Front text" "Back text" [DeckName]
# ==============================================================================
FRONT="$1"
BACK="$2"
DECK="${3:-Default}"

if [ -z "$FRONT" ] || [ -z "$BACK" ]; then
  echo "Usage: anki-add-card.sh \"Front Question\" \"Back Answer\" [DeckName]"
  exit 1
fi

if ! curl -s --max-time 1 http://localhost:8765 >/dev/null 2>&1; then
  echo "Error: Anki is not running or AnkiConnect is not installed."
  exit 1
fi

PAYLOAD=$(jq -n \
  --arg deck "$DECK" \
  --arg front "$FRONT" \
  --arg back "$BACK" \
  '{
    action: "addNote",
    version: 6,
    params: {
      note: {
        deckName: $deck,
        modelName: "Basic",
        fields: {
          Front: $front,
          Back: $back
        },
        options: {
          allowDuplicate: false
        },
        tags: ["omarchy-cli"]
      }
    }
  }')

RESPONSE=$(curl -s -X POST http://localhost:8765 -d "$PAYLOAD")
ERROR=$(echo "$RESPONSE" | jq -r '.error')

if [ "$ERROR" != "null" ]; then
  echo "Failed to add card: $ERROR"
  exit 1
else
  NOTE_ID=$(echo "$RESPONSE" | jq -r '.result')
  echo "Card added successfully! Note ID: $NOTE_ID (Deck: $DECK)"
fi

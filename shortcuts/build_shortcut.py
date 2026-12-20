"""Generate the unsigned NaviBeat Bridge shortcut as a property list.

Usage:
    python3 shortcuts/build_shortcut.py --out "dist/NaviBeat Bridge.unsigned.shortcut"
    shortcuts sign --mode anyone \\
        -i "dist/NaviBeat Bridge.unsigned.shortcut" -o "shortcuts/NaviBeat Bridge.shortcut"

The structure mirrors docs/SHORTCUT_SPEC.md: read ``action`` from the JSON input, run the matching
NaviBeat App Intent, answer with a JSON dictionary. Intent identifiers come from the app's own
``Metadata.appintents/extract.actionsdata``.
"""

from __future__ import annotations

import argparse
import plistlib
import uuid
from pathlib import Path
from typing import Any

BUNDLE_ID = "app.navibeat.NaviBeatApp"
TEAM_ID = "83TR837V9N"
_NAMESPACE = uuid.UUID("6f1b0f0e-5b0e-4d6e-9c55-6e6a9d0a7b11")
_OBJ = "\ufffc"  # attachment placeholder used by Shortcuts text tokens

# action -> (intent identifier, extra intent parameters)
COMMANDS: dict[str, tuple[str, dict[str, Any]]] = {
    "play_pause": ("TogglePlaybackIntent", {}),
    "pause": ("PausePlaybackIntent", {}),
    "resume": ("ResumePlaybackIntent", {}),
    "next": ("NextTrackIntent", {}),
    "previous": ("PreviousTrackIntent", {}),
    "favorite": ("LikeCurrentTrackIntent", {}),
    "toggle_favorite": ("ToggleFavoriteIntent", {}),
    "shuffle_library": ("ShuffleLibraryIntent", {}),
    "play_favorites": ("PlayFavoritesIntent", {}),
    "automix_on": ("TurnOnAutoMixIntent", {}),
    "automix_off": ("TurnOffAutoMixIntent", {}),
    "toggle_automix": ("ToggleAutoMixIntent", {}),
    "offline_on": ("SetOfflineModeIntent", {"enabled": True}),
    "offline_off": ("SetOfflineModeIntent", {"enabled": False}),
}


# What the Accessibility backend cannot do: NaviBeat's menu has no explicit entry for these.
EXTRAS = frozenset(
    {
        "favorite",
        "shuffle_library",
        "play_favorites",
        "automix_on",
        "automix_off",
        "offline_on",
        "offline_off",
    }
)


def uid(*parts: str) -> str:
    return str(uuid.uuid5(_NAMESPACE, "/".join(parts))).upper()


def attachment(output_uuid: str, output_name: str, prop: str | None = None) -> dict[str, Any]:
    data: dict[str, Any] = {
        "OutputName": output_name,
        "OutputUUID": output_uuid,
        "Type": "ActionOutput",
    }
    if prop is not None:
        data["Aggrandizements"] = [
            {
                "PropertyName": prop,
                "PropertyUserInfo": {"WFLinkEntityContentPropertyUserInfoPropertyIdentifier": prop},
                "Type": "WFPropertyVariableAggrandizement",
            }
        ]
    return data


def token_attachment(inner: dict[str, Any]) -> dict[str, Any]:
    return {"Value": inner, "WFSerializationType": "WFTextTokenAttachment"}


def text(value: str) -> dict[str, Any]:
    return {"Value": {"string": value}, "WFSerializationType": "WFTextTokenString"}


def text_ref(ref: dict[str, Any]) -> dict[str, Any]:
    return {
        "Value": {"attachmentsByRange": {"{0, 1}": ref}, "string": _OBJ},
        "WFSerializationType": "WFTextTokenString",
    }


def item_text(key: str, value: dict[str, Any]) -> dict[str, Any]:
    return {"WFItemType": 0, "WFKey": text(key), "WFValue": value}


def item_bool(key: str, value: bool) -> dict[str, Any]:
    return {
        "WFItemType": 4,
        "WFKey": text(key),
        "WFValue": {"Value": value, "WFSerializationType": "WFNumberSubstitutableState"},
    }


def action(identifier: str, params: dict[str, Any]) -> dict[str, Any]:
    return {"WFWorkflowActionIdentifier": identifier, "WFWorkflowActionParameters": params}


def intent(name: str, action_uuid: str, extra: dict[str, Any]) -> dict[str, Any]:
    params: dict[str, Any] = {
        "AppIntentDescriptor": {
            "AppIntentIdentifier": name,
            "BundleIdentifier": BUNDLE_ID,
            "Name": "NaviBeat",
            "TeamIdentifier": TEAM_ID,
        },
        "UUID": action_uuid,
        **extra,
    }
    return action(f"{BUNDLE_ID}.{name}", params)


def dictionary(action_uuid: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    return action(
        "is.workflow.actions.dictionary",
        {
            "UUID": action_uuid,
            "WFItems": {
                "Value": {"WFDictionaryFieldValueItems": items},
                "WFSerializationType": "WFDictionaryFieldValue",
            },
        },
    )


def output(action_uuid: str, source_uuid: str) -> dict[str, Any]:
    ref = text_ref(attachment(source_uuid, "Dictionary"))
    return action(
        "is.workflow.actions.output",
        {
            "UUID": action_uuid,
            "WFNoOutputSurfaceBehavior": "DoNothing",
            "WFOutput": ref,
        },
    )


def conditional(group: str, mode: int, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    params: dict[str, Any] = {"GroupingIdentifier": group, "WFControlFlowMode": mode}
    if mode == 2:
        params["UUID"] = uid(group, "end")
    params.update(extra or {})
    return action("is.workflow.actions.conditional", params)


def branch(name: str, action_uuid_in: str, body: list[dict[str, Any]]) -> list[dict[str, Any]]:
    group = uid(name, "group")
    condition = conditional(
        group,
        0,
        {
            "WFCondition": 4,
            "WFConditionalActionString": name,
            "WFInput": {
                "Type": "Variable",
                "Variable": token_attachment(attachment(action_uuid_in, "Text")),
            },
        },
    )
    return [condition, *body, conditional(group, 1), conditional(group, 2)]


def _track_actions(chosen_text: str) -> list[dict[str, Any]]:
    track = uid("get_current_track", "intent")
    track_dict = uid("get_current_track", "dict")
    return branch(
        "get_current_track",
        chosen_text,
        [
            intent("GetCurrentTrackIntent", track, {}),
            dictionary(
                track_dict,
                [
                    item_bool("ok", True),
                    item_text("title", text_ref(attachment(track, "Get Current Track", "title"))),
                    item_text("artist", text_ref(attachment(track, "Get Current Track", "artist"))),
                    item_text("album", text_ref(attachment(track, "Get Current Track", "album"))),
                ],
            ),
            output(uid("get_current_track", "out"), track_dict),
        ],
    )


def build(*, full: bool) -> list[dict[str, Any]]:
    parsed = uid("parsed")
    chosen = uid("chosen")
    chosen_text = uid("chosen", "text")
    actions: list[dict[str, Any]] = [
        action(
            "is.workflow.actions.detect.dictionary",
            {"UUID": parsed, "WFInput": token_attachment({"Type": "ExtensionInput"})},
        ),
        action(
            "is.workflow.actions.getvalueforkey",
            {
                "UUID": chosen,
                "WFDictionaryKey": "action",
                "WFGetDictionaryValueType": "Value",
                "WFInput": token_attachment(attachment(parsed, "Dictionary")),
            },
        ),
        action(
            "is.workflow.actions.detect.text",
            {
                "UUID": chosen_text,
                "WFInput": token_attachment(attachment(chosen, "Dictionary Value")),
            },
        ),
    ]

    if full:
        actions += _track_actions(chosen_text)

    for name, (intent_name, extra) in COMMANDS.items():
        if not full and name not in EXTRAS:
            continue
        intent_uuid = uid(name, "intent")
        dict_uuid = uid(name, "dict")
        actions += branch(
            name,
            chosen_text,
            [
                intent(intent_name, intent_uuid, extra),
                dictionary(dict_uuid, [item_bool("ok", True), item_text("action", text(name))]),
                output(uid(name, "out"), dict_uuid),
            ],
        )

    fallback = uid("unknown", "dict")
    actions += [
        dictionary(
            fallback,
            [item_bool("ok", False), item_text("error", text("unknown action"))],
        ),
        output(uid("unknown", "out"), fallback),
    ]
    return actions


def workflow(*, full: bool = False) -> dict[str, Any]:
    return {
        "WFWorkflowActions": build(full=full),
        "WFWorkflowClientVersion": "2700",
        "WFWorkflowMinimumClientVersion": 900,
        "WFWorkflowMinimumClientVersionString": "900",
        "WFWorkflowIcon": {
            "WFWorkflowIconStartColor": 4282601983,
            "WFWorkflowIconGlyphNumber": 59511,
        },
        "WFWorkflowImportQuestions": [],
        "WFWorkflowInputContentItemClasses": ["WFStringContentItem"],
        "WFWorkflowTypes": [],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--profile",
        choices=["extras", "full"],
        default="extras",
        help="extras: only what the ax backend cannot do (default); "
        "full: every action, for the standalone shortcuts backend",
    )
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(
        plistlib.dumps(workflow(full=args.profile == "full"), fmt=plistlib.FMT_BINARY)
    )
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()

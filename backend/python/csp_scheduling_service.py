import json
import sys
import logging
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger(__name__)

### Check if a room has a scheduling conflict with existing reservations.
def has_conflict(
    room_id: int,
    start_time: datetime,
    end_time: datetime,
    reservations: list[dict],
) -> bool:
    logger.debug("Checking conflicts for room_id=%s, start_time=%s, end_time=%s", room_id, start_time, end_time)
    for res in reservations:
        if int(res["roomId"]) != room_id:
            continue
        if res.get("status") not in ("CONFIRMED", "ACTIVE"):
            logger.debug("Reservation %s is not confirmed or active. Skipping.", res["id"])
            continue

        res_start = datetime.fromisoformat(res["startTime"])
        res_end = datetime.fromisoformat(res["endTime"])

        # Two intervals overlap when each starts before the other ends
        if res_start < end_time and res_end > start_time:
            logger.debug("Conflict found with reservation: %s", res)
            return True
    logger.debug("No conflicts found for room_id=%s", room_id)
    return False


### Check if a room meets the requested criteria.
def is_consistent(
    room: dict,
    requested_capacity: int,
    room_type: str,
    start_time: datetime,
    end_time: datetime,
    reservations: list[dict],
) -> bool:
    logger.debug("Checking consistency for room: %s", room)
    # Constraint 1: Capacity
    if int(room["capacity"]) < requested_capacity:
        logger.debug("Room %s rejected due to insufficient capacity: %s < %s", room["id"], room["capacity"], requested_capacity)
        return False
    logger.info("Room %s is consistent with capacity constraint.", room["id"])

    # Constraint 2: Room type
    if room_type != "ANY" and room["roomType"].upper() != room_type:
        logger.debug("Room %s rejected due to type mismatch: %s != %s", room["id"], room["roomType"].upper(), room_type)
        return False

    # Constraint 3: Temporal conflict check
    if has_conflict(int(room["id"]), start_time, end_time, reservations):
        logger.debug("Room %s rejected due to scheduling conflict.", room["id"])
        return False

    logger.info("Room %s is consistent with all constraints.", room["id"])
    return True


## Find available rooms based on the requested criteria.
def find_available_rooms(
    requested_capacity: int,
    room_type: str,
    start_time_str: str,
    end_time_str: str,
    rooms: list[dict],
    reservations: list[dict],
) -> list[int]:

    logger.info("Finding available rooms with capacity=%s, type=%s, start_time=%s, end_time=%s", requested_capacity, room_type, start_time_str, end_time_str)
    start_time = datetime.fromisoformat(start_time_str)
    end_time = datetime.fromisoformat(end_time_str)
    logger.debug("Start time: %s, End time: %s", start_time, end_time)

    if end_time <= start_time:
        logger.warning("End time %s is not after start time %s. Returning empty list.", end_time, start_time)
        return []

    normalized_type = (room_type or "ANY").strip().upper()

    # Best-fit value ordering: smallest sufficient capacity first
    ordered_domain = sorted(
        rooms, key=lambda r: (int(r["capacity"]), str(r.get("roomNumber", "")))
    )

    valid_room_ids: list[int] = []

    logger.info("Ordered rooms for evaluation: %s", [r["id"] for r in ordered_domain])
    def backtrack(index: int) -> None:
        if index >= len(ordered_domain):
            return
        candidate = ordered_domain[index]
        if is_consistent(
            candidate,
            requested_capacity,
            normalized_type,
            start_time,
            end_time,
            reservations,
        ):
            logger.info("Room %s is valid and added to the list.", candidate["id"])
            valid_room_ids.append(int(candidate["id"]))
        backtrack(index + 1)

    logger.info("Starting backtracking search for available rooms.")
    backtrack(0)
    logger.info("Backtracking search completed. Valid room IDs found: %s", valid_room_ids)
    return valid_room_ids


## Main entry point for the scheduling service.
if __name__ == "__main__":
    logger.info("Starting CSP Scheduling Service...")
    payload = json.loads(sys.stdin.read())
    result_ids = find_available_rooms(
        requested_capacity=int(payload["requestedCapacity"]),
        room_type=payload.get("roomType", "ALL"),
        start_time_str=payload["startTime"],
        end_time_str=payload["endTime"],
        rooms=payload["rooms"],
        reservations=payload["reservations"],
    )
    logger.info("Available room IDs: %s", result_ids)
    print(json.dumps({"roomIds": result_ids}))
import socket
import time
import logging
from typing import Optional, Tuple, Dict, Any

logger = logging.getLogger("TexecomPremier")

# Area bitmask mapping for Premier 816 (Areas A, B, C, D)
AREA_MASKS: Dict[str, int] = {
    "A": 0x01,  # 1
    "B": 0x02,  # 2
    "C": 0x04,  # 4
    "D": 0x08,  # 8
    "1": 0x01,
    "2": 0x02,
    "3": 0x04,
    "4": 0x08,
}

# Virtual Keypad key codes mapped from decompiled Texecom APK KeypadActivity
KEYPAD_KEYS: Dict[str, int] = {
    "1": 1,
    "2": 2,
    "3": 3,
    "4": 4,
    "5": 5,
    "6": 6,
    "7": 7,
    "8": 8,
    "9": 9,
    "0": 10,
    "omit": 11,
    "menu": 12,
    "yes": 13,
    "tick": 13,
    "part": 14,
    "no": 15,
    "cross": 15,
    "area": 16,
    "chime": 20,
    "reset": 21,
    "up": 22,
    "down": 23,
}


class TexecomPremier:
    """
    Client for Texecom Premier 816 (and Premier International / Elite) alarm panels
    communicating via ComIP / SmartCom over standard Crestron/Simple protocol.
    """

    def __init__(self, host: str, port: int = 10001, udl_password: str = "1234", timeout: float = 8.0):
        self.host = host
        self.port = int(port)
        self.udl_password = str(udl_password)
        self.timeout = timeout
        self.sock: Optional[socket.socket] = None
        self.connected: bool = False
        self.logged_in: bool = False
        self.panel_type: str = "Unknown"

    def _frame_command(self, payload: bytes) -> bytes:
        """Encloses payload in Texecom Simple protocol frame delimiters '\\' and '/'."""
        return b"\\" + payload + b"/"

    def _send_raw(self, frame: bytes) -> None:
        """Sends raw framed bytes over the socket."""
        if not self.sock:
            raise ConnectionError("Socket not connected")
        self.sock.sendall(frame)

    def _read_response(self, timeout: Optional[float] = None) -> bytes:
        """
        Reads from socket until data is received or timeout occurs.
        Strips surrounding '\\r', '\\n' and frame delimiters if present.
        """
        if not self.sock:
            raise ConnectionError("Socket not connected")
        
        orig_timeout = self.sock.gettimeout()
        if timeout is not None:
            self.sock.settimeout(timeout)

        try:
            buffer = bytearray()
            start_time = time.time()
            max_wait = timeout if timeout is not None else self.timeout

            while time.time() - start_time < max_wait:
                try:
                    chunk = self.sock.recv(256)
                    if not chunk:
                        break
                    buffer.extend(chunk)
                    # If we got a complete reply (often ends with newline or contains OK/ERROR)
                    if b"OK" in buffer or b"ERROR" in buffer or len(buffer) >= 16:
                        break
                except socket.timeout:
                    if buffer:
                        break
                    raise

            return bytes(buffer)
        finally:
            if self.sock:
                self.sock.settimeout(orig_timeout)

    def connect(self) -> Tuple[bool, str]:
        """
        Connects to the panel's TCP port and performs UDL password login.
        Returns:
            (success: bool, message: str)
        """
        self.disconnect()
        try:
            logger.info("Connecting to Texecom panel at %s:%d...", self.host, self.port)
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(self.timeout)
            self.sock.connect((self.host, self.port))
            self.connected = True

            # Wait briefly for connection stabilization and flush initial greeting if any
            time.sleep(0.3)
            self.sock.settimeout(0.5)
            try:
                self.sock.recv(256)
            except (socket.timeout, BlockingIOError):
                pass
            self.sock.settimeout(self.timeout)

            # Step 1: Send UDL Password (\W<password>/)
            logger.debug("Sending UDL Password: %s", self.udl_password)
            login_frame = self._frame_command(b"W" + self.udl_password.encode("ascii"))
            self._send_raw(login_frame)

            response = self._read_response()
            logger.debug("Login response: %r", response)

            if b"OK" in response:
                self.logged_in = True
                # Query panel model info (\I/)
                self.panel_type = self.query_panel_type()
                return True, f"Successfully connected and logged in to panel ({self.panel_type})"
            elif b"ERROR" in response:
                self.disconnect()
                return False, "Panel rejected UDL password (Received ERROR)"
            else:
                self.disconnect()
                return False, f"Unexpected response during login: {response.decode('ascii', errors='replace')}"

        except socket.timeout:
            self.disconnect()
            return False, f"Connection timed out while contacting {self.host}:{self.port}"
        except ConnectionRefusedError:
            self.disconnect()
            return False, f"Connection refused by {self.host}:{self.port}. Is ComIP port open?"
        except Exception as e:
            self.disconnect()
            return False, f"Failed to connect: {e}"

    def query_panel_type(self) -> str:
        """Sends \\I/ to query panel description."""
        try:
            self._send_raw(self._frame_command(b"I"))
            resp = self._read_response(timeout=2.0)
            clean_str = resp.decode("ascii", errors="replace").strip().replace("\r", "").replace("\n", "")
            return clean_str if clean_str else "Premier 816"
        except Exception as e:
            logger.warning("Could not query panel type: %s", e)
            return "Premier 816"

    def heartbeat(self) -> bool:
        """Sends keepalive heartbeat (\\V/)."""
        try:
            self._send_raw(self._frame_command(b"V"))
            resp = self._read_response(timeout=2.0)
            return b"OK" in resp
        except Exception:
            return False

    def arm(self, area: str = "A") -> Tuple[bool, str]:
        """
        Arms the specified area.
        Premier 816 uses command 'A' (0x41) followed by the area bitmask.
        """
        mask = AREA_MASKS.get(str(area).upper(), 0x01)
        payload = bytes([ord("A"), mask])
        self._send_raw(self._frame_command(payload))
        resp = self._read_response(timeout=3.0)
        logger.debug("Arm response: %r", resp)
        if b"OK" in resp:
            return True, f"Area {area} armed successfully"
        elif b"ERROR" in resp:
            return False, f"Arming Area {area} failed (panel returned ERROR)"
        return True, f"Arm command sent for Area {area} (response: {resp!r})"

    def disarm(self, area: str = "A") -> Tuple[bool, str]:
        """
        Disarms the specified area.
        Premier 816 uses command 'D' (0x44) followed by the area bitmask.
        """
        mask = AREA_MASKS.get(str(area).upper(), 0x01)
        payload = bytes([ord("D"), mask])
        self._send_raw(self._frame_command(payload))
        resp = self._read_response(timeout=3.0)
        logger.debug("Disarm response: %r", resp)
        if b"OK" in resp:
            return True, f"Area {area} disarmed successfully"
        elif b"ERROR" in resp:
            return False, f"Disarming Area {area} failed (panel returned ERROR)"
        return True, f"Disarm command sent for Area {area} (response: {resp!r})"

    def part_arm(self, area: str = "A") -> Tuple[bool, str]:
        """
        Part-arms the specified area.
        Premier 816 uses command 'Y' (0x59) followed by the area bitmask.
        """
        mask = AREA_MASKS.get(str(area).upper(), 0x01)
        payload = bytes([ord("Y"), mask])
        self._send_raw(self._frame_command(payload))
        resp = self._read_response(timeout=3.0)
        logger.debug("Part-arm response: %r", resp)
        if b"OK" in resp:
            return True, f"Area {area} part-armed successfully"
        elif b"ERROR" in resp:
            return False, f"Part-arming Area {area} failed (panel returned ERROR)"
        return True, f"Part-arm command sent for Area {area} (response: {resp!r})"

    def reset(self, area: str = "A") -> Tuple[bool, str]:
        """Resets the specified area using command 'R' (0x52)."""
        mask = AREA_MASKS.get(str(area).upper(), 0x01)
        payload = bytes([ord("R"), mask])
        self._send_raw(self._frame_command(payload))
        resp = self._read_response(timeout=3.0)
        return True, f"Reset command sent for Area {area} (response: {resp!r})"

    def send_key(self, key: str, keypad_number: int = 1) -> bool:
        """
        Simulates pressing a physical keypad key.
        Command: '\\' + 'K' (0x4B) + KeypadNumber (0x01) + KeyCode + '/'
        """
        key_code = KEYPAD_KEYS.get(key.lower())
        if key_code is None:
            raise ValueError(f"Unknown keypad key: {key}")
        payload = bytes([ord("K"), keypad_number, key_code])
        self._send_raw(self._frame_command(payload))
        resp = self._read_response(timeout=2.0)
        return b"OK" in resp or len(resp) > 0

    def get_lcd_text(self) -> str:
        """
        Queries the current 32-character (2 lines x 16 chars) LCD display of Keypad 1.
        Command: '\\L/'
        """
        self._send_raw(self._frame_command(b"L"))
        resp = self._read_response(timeout=2.0)
        text = resp.decode("ascii", errors="replace").replace("\r", "").replace("\n", "")
        # Format as 2 lines of 16 characters if length >= 32
        if len(text) >= 32:
            return f"{text[:16]}\n{text[16:32]}"
        return text

    def get_area_status(self) -> Dict[str, Any]:
        """
        Queries area armed status for Premier 816.
        Command: '\\P\\x07\\x0A/' (AreaStart=7, AreaEnd=10)
        Returns dictionary of arming state per area.
        """
        payload = bytes([ord("P"), 7, 10])
        self._send_raw(self._frame_command(payload))
        raw = self._read_response(timeout=2.0)
        
        status = {}
        if len(raw) >= 10:
            for idx, area_letter in enumerate(["A", "B", "C", "D"]):
                bit = 1 << idx
                # Premier 816 status mapping from decompiled setAreaOutputs:
                # BUFFER[9]: Full Armed
                # BUFFER[1]: Part Armed (bits shifted 4)
                # BUFFER[0]: Exit Delay (bits shifted 4)
                full_armed = bool(raw[9] & bit) if len(raw) > 9 else False
                part_armed = bool(raw[1] & (bit << 4)) if len(raw) > 1 else False
                exit_delay = bool(raw[0] & (bit << 4)) if len(raw) > 0 else False
                
                status[area_letter] = {
                    "full_armed": full_armed,
                    "part_armed": part_armed,
                    "exit_delay": exit_delay,
                    "disarmed": not (full_armed or part_armed),
                }
        return status

    def disconnect(self) -> None:
        """Sends clean hangup (\\H/) and closes socket."""
        if self.sock:
            if self.logged_in:
                try:
                    self._send_raw(self._frame_command(b"H"))
                    self._read_response(timeout=1.0)
                except Exception:
                    pass
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock = None
        self.connected = False
        self.logged_in = False

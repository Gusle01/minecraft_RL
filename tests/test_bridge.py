import os
import socket
import subprocess
import unittest
from dataclasses import fields
from pathlib import Path
from unittest.mock import patch

from genesis.environment.connection import monitor
from genesis.environment.actions import Action
from genesis.environment.minecraft import exchange
from genesis.environment.observation import Observation
from genesis.environment.protocol import HEADER, MAGIC, RewardSignals, query


class ProtocolTests(unittest.TestCase):
    def test_limits(self):
        for action in (Action(128), Action(yaw=-31), Action(pitch=31), Action(ticks=0), Action(ticks=9)):
            with self.assertRaises(ValueError):
                action.encode(bytes(32))
        with self.assertRaises(ValueError):
            Action().encode(b"")

    def test_truncated_frame(self):
        client, peer = socket.socketpair()
        with client, peer:
            peer.sendall(HEADER.pack(MAGIC, 1, 5, 27689, 0) + bytes(45))
            peer.shutdown(socket.SHUT_WR)
            with self.assertRaises(ConnectionError):
                exchange(client, 0, bytes(32), Action())

    def test_boundary(self):
        self.assertEqual([f.name for f in fields(Observation)], ["rgb", "previous_action"])
        self.assertEqual([f.name for f in fields(RewardSignals)], ["health", "hunger", "dead"])
        with self.assertRaises(TypeError):
            Observation(bytes(27648), (), health=10)
        with self.assertRaises(ValueError):
            Observation(b"", ())

    def test_invalid_header(self):
        for version, size, step in [(2, 41, 1), (1, 65535, 1), (1, 41, 2)]:
            client, peer = socket.socketpair()
            with client, peer:
                peer.sendall(HEADER.pack(MAGIC, version, 2, size, step))
                with self.assertRaises(ValueError):
                    query(client, 1)

    def test_truncated(self):
        client, peer = socket.socketpair()
        with client, peer:
            peer.sendall(b"GEN")
            peer.shutdown(socket.SHUT_WR)
            with self.assertRaises(ConnectionError):
                query(client, 1)

    def test_java(self):
        java = Path(os.environ["JAVA_HOME"]) / "bin/java.exe"
        process = subprocess.Popen([java, "-cp", ".tools", "Fixture"], stdout=subprocess.PIPE)
        try:
            address = ("127.0.0.1", int(process.stdout.readline()))
            with socket.create_connection(address, 3) as sock:
                with self.assertRaises(ConnectionError):
                    exchange(sock, 0, b"x" * 32, Action())
            with socket.create_connection(address, 3) as sock:
                action = Action(49, -10, 12, 4)
                observation, stats = exchange(sock, 0, bytes(32), action)
                self.assertEqual(observation.rgb[:4], bytes([49, 246, 12, 4]))
                self.assertEqual(observation.previous_action, action.values())
                self.assertEqual(stats.tick, 712)
                self.assertIsNone(query(sock, 1))
                self.assertEqual(query(sock, 2), stats)
                obs, state, wide, body = exchange(sock, 3, bytes(32), action, True)
                self.assertAlmostEqual(body.health, 0.875)
                self.assertAlmostEqual(body.vector()[-1], 0.0625)
                self.assertEqual((obs, state, len(wide)), (observation, stats, 34992))
            with socket.create_connection(address, 3) as sock:
                self.assertEqual(query(sock, 0), stats)
                state = query(sock, 1)
                self.assertEqual(state.position, (-12, 64, 90))
                self.assertEqual(state.reward, RewardSignals(17.5, 8, False))
                with self.assertRaises(ConnectionError):
                    query(sock, 1)
            with socket.create_connection(address, 3) as sock:
                sock.sendall(HEADER.pack(MAGIC, 9, 1, 0, 0))
                self.assertEqual(sock.recv(1), b"")
            config = dict(port=address[1], timeout=3, attempts=2, hz=5)
            with patch("genesis.environment.connection.socket.create_connection",
                       side_effect=[TimeoutError(), socket.create_connection(address, 3)]):
                self.assertEqual(list(monitor(config, 1)), [(0, state)])
        finally:
            process.terminate()
            process.wait(timeout=5)
            process.stdout.close()

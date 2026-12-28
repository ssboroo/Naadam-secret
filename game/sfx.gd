class_name Sfx
extends Node

var _player: AudioStreamPlayer

func _ready() -> void:
	_player = AudioStreamPlayer.new()
	add_child(_player)

func play_tone(freq: float, ms: int = 120, volume: float = 0.25) -> void:
	var sample := AudioStreamWAV.new()
	sample.format = AudioStreamWAV.FORMAT_16_BITS
	sample.mix_rate = 22050
	sample.stereo = false
	var count := int(22050 * ms / 1000.0)
	var data := PackedByteArray()
	data.resize(count * 2)
	for i in count:
		var env := 1.0 - float(i) / float(count)
		var s := int(sin(TAU * freq * float(i) / 22050.0) * 32767.0 * volume * env)
		data[i * 2] = s & 0xFF
		data[i * 2 + 1] = (s >> 8) & 0xFF
	sample.data = data
	_player.stream = sample
	_player.play()

func click() -> void:
	play_tone(660, 70, 0.18)

func success() -> void:
	play_tone(880, 140, 0.22)

func alert() -> void:
	play_tone(240, 180, 0.25)

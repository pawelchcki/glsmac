SUBDIR( map )
SUBDIR( resource )
SUBDIR( rules )
SUBDIR( settings )
SUBDIR( slot )
SUBDIR( connection )
SUBDIR( faction )
SUBDIR( animation )
SUBDIR( unit )
SUBDIR( base )
SUBDIR( event )
SUBDIR( turn )
SUBDIR( technology )
SUBDIR( diplomacy )
SUBDIR( council )
SUBDIR( social )

SET( SRC ${SRC}

	${PWD}/ai/LandOrders.cpp
	${PWD}/ai/Research.cpp
	${PWD}/Random.cpp
	${PWD}/Bindings.cpp
	${PWD}/State.cpp
	${PWD}/Game.cpp
	${PWD}/GameOpening.cpp
	${PWD}/GameColony.cpp
	${PWD}/GameUnitDisband.cpp
	${PWD}/combat/Casualty.cpp
	${PWD}/combat/Capital.cpp
	${PWD}/espionage/Sabotage.cpp
	${PWD}/espionage/Subversion.cpp
	${PWD}/editor/Vehicle.cpp
	${PWD}/editor/MapFile.cpp
	${PWD}/victory/HallOfFame.cpp
	${PWD}/victory/Victory.cpp
	${PWD}/victory/Bindings.cpp
	${PWD}/workshop/Catalog.cpp
	${PWD}/workshop/Operation.cpp
	${PWD}/persistence/SavedWorld.cpp
	${PWD}/persistence/Hotseat.cpp
	${PWD}/GameResearch.cpp
	${PWD}/GameEnergy.cpp
	${PWD}/TileTarget.cpp
	${PWD}/Account.cpp
	${PWD}/Player.cpp
	${PWD}/MapObject.cpp
	${PWD}/ResourceRelated.cpp

	PARENT_SCOPE )

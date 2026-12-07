#pragma once

namespace game::backend::persistence {

// Wait for the browser's persistent mount to commit before reporting success.
void SyncStorage();

}// namespace game::backend::persistence

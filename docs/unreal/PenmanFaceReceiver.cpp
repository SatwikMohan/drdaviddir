#include "PenmanFaceReceiver.h"

#include "Async/Async.h"
#include "Components/SkeletalMeshComponent.h"
#include "Dom/JsonObject.h"
#include "IWebSocket.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "WebSocketsModule.h"

APenmanFaceReceiver::APenmanFaceReceiver()
{
    PrimaryActorTick.bCanEverTick = true;
}

void APenmanFaceReceiver::BeginPlay()
{
    Super::BeginPlay();
    Connect();
}

void APenmanFaceReceiver::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (Socket.IsValid())
    {
        Socket->OnMessage().Clear();
        Socket->OnClosed().Clear();
        Socket->OnConnectionError().Clear();
        Socket->Close();
        Socket.Reset();
    }
    Super::EndPlay(EndPlayReason);
}

void APenmanFaceReceiver::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (Socket.IsValid() && Socket->IsConnected()) return;
    ReconnectSeconds -= DeltaSeconds;
    if (ReconnectSeconds <= 0.0f)
    {
        ReconnectSeconds = 2.0f;
        Connect();
    }
}

void APenmanFaceReceiver::Connect()
{
    if (Socket.IsValid())
    {
        Socket->OnMessage().Clear();
        Socket->OnClosed().Clear();
        Socket->OnConnectionError().Clear();
        Socket->Close();
    }
    Socket = FWebSocketsModule::Get().CreateWebSocket(BackendSocketUrl);
    TWeakObjectPtr<APenmanFaceReceiver> WeakSelf(this);
    Socket->OnMessage().AddLambda([WeakSelf](const FString& Message)
    {
        AsyncTask(ENamedThreads::GameThread, [WeakSelf, Message]()
        {
            if (WeakSelf.IsValid()) WeakSelf->ApplyFrame(Message);
        });
    });
    Socket->Connect();
}

void APenmanFaceReceiver::ApplyFrame(const FString& Message)
{
    if (!FaceMesh) return;
    TSharedPtr<FJsonObject> Frame;
    const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Message);
    if (!FJsonSerializer::Deserialize(Reader, Frame) || !Frame.IsValid()) return;
    FString Type;
    if (!Frame->TryGetStringField(TEXT("type"), Type) || Type != TEXT("face")) return;
    const TSharedPtr<FJsonObject>* Morphs = nullptr;
    if (!Frame->TryGetObjectField(TEXT("morphs"), Morphs) || !Morphs || !Morphs->IsValid()) return;
    for (const auto& Entry : (*Morphs)->Values)
    {
        double Weight = 0.0;
        if (Entry.Value.IsValid() && Entry.Value->TryGetNumber(Weight))
        {
            FaceMesh->SetMorphTarget(FName(*Entry.Key), FMath::Clamp(static_cast<float>(Weight), 0.0f, 1.0f));
        }
    }
}

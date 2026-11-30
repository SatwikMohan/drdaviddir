#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "PenmanFaceReceiver.generated.h"

class IWebSocket;
class USkeletalMeshComponent;

UCLASS()
class APenmanFaceReceiver : public AActor
{
    GENERATED_BODY()

public:
    APenmanFaceReceiver();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void Tick(float DeltaSeconds) override;

    UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category="Penman")
    TObjectPtr<USkeletalMeshComponent> FaceMesh;

    // Use the backend host's LAN address when Unreal runs on another machine.
    UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category="Penman")
    FString BackendSocketUrl = TEXT("ws://127.0.0.1:8000/avatar-control?role=unreal");

private:
    void Connect();
    void ApplyFrame(const FString& Message);
    TSharedPtr<IWebSocket> Socket;
    float ReconnectSeconds = 0.0f;
};
